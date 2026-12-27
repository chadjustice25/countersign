"""`harness gate <spec>`: run a task's gate and print its verdict (docs/CONTRACTS.md §2).

The gate runs with the task's worktree as its working directory, stdin closed, the
spec's timeout, and HARNESS_TASK_ID, HARNESS_SPEC, HARNESS_OWNED, HARNESS_EXPORT_DIR
set. On timeout its whole process group is killed and the verdict is ERROR.

Environment (F01, RV): the gate does not inherit the caller's environment. It gets the names
in the `gate` config's env.pass (PATH, HOME, TMPDIR and the like), the names its spec lists
in gate.env, each only if the caller has it set, and the HARNESS_* variables above. So a
token in the orchestrator's environment never reaches a test script unless a reviewed spec
names it. Output (I11): each stream is read as it comes and only its last output.max_bytes
are held; a cut stream gets a detail line saying how much was dropped. The result line is
the last line printed, so it is always in what is kept.

The `gate` config name (harnesslib/policy/gate.json, then the project's .harness/gate.json, then
the personal layer; `harness config show gate`): keys env.pass (a list of names) and
output.max_bytes (at least 4096). A personal layer may only narrow them: drop names from
env.pass, lower output.max_bytes (§16 rule 2, D63). Checks: bad-shape, unknown-key, bad-env,
bad-max-bytes, personal-widens-env, personal-raises-max-bytes, personal-not-allowed.

Verdict: the exit code decides (0 PASS, 1 FAIL, 3 ERROR, other FAIL, unless the spec's
gate.exit_map translates a wrapped tool's code to FAIL or ERROR, D43), and the result
line must agree with it. Exit 0 without a PASS line is ERROR: a pass needs a receipt.
A result line that contradicts the exit code is ERROR: the gate cannot be trusted.
A FAIL with no result line stays FAIL, with a reason made from the last output.
A spec or gate that cannot run (no header, missing gate, gate or spec inside the worktree,
a relative gate with no checkout to resolve it against) is ERROR: the work was never judged.
gate.argv[0] may be repo-relative: it resolves against the git checkout that holds the spec,
never the worktree, and the inside-the-worktree refusal applies after resolving (D53, D54).

Output: up to 40 detail lines, then one result line, on stdout for PASS and stderr
otherwise; --json prints the run as one JSON object instead (for the evidence log).
"""
from __future__ import annotations

import collections
import json
import os
import signal
import subprocess
import sys
import threading
import time
from typing import Any, Deque, Dict, List, Optional

from harnesslib import config
from harnesslib.config import Finding

from harnesslib import result as r
from harnesslib.repo import find_root
from harnesslib.spec import ENV_NAME, SpecError, checkout_of, gate_fields, read_header, resolve_gate

KILL_GRACE_S = 2
READ_CHUNK = 65536
MIN_OUTPUT_BYTES = 4096  # room for 40 detail lines and the result line
CONFIG_KEYS = {"notes": None, "env": {"pass"}, "output": {"max_bytes"}}


def config_check(cfg: Dict[str, Any]) -> List[Finding]:
    out: List[Finding] = []
    for key, val in sorted(cfg.items()):
        if key not in CONFIG_KEYS:
            out.append(Finding("unknown-key", key, f"not a gate setting; known: {', '.join(sorted(CONFIG_KEYS))}"))
        elif CONFIG_KEYS[key] is not None:
            if not isinstance(val, dict):
                out.append(Finding("bad-shape", key, "must be an object"))
                continue
            for sub in sorted(set(val) - CONFIG_KEYS[key]):
                out.append(Finding("unknown-key", f"{key}.{sub}", f"not a gate setting; known: "
                                   f"{', '.join(f'{key}.{k}' for k in sorted(CONFIG_KEYS[key]))}"))
    names = pass_names(cfg)
    if names is None:
        out.append(Finding("bad-env", "env.pass", "must be a list of environment variable names"))
    else:
        for name in names:
            if not ENV_NAME.match(name):
                out.append(Finding("bad-env", "env.pass", f"{name!r} is not an environment variable name"))
            elif name.upper().startswith("HARNESS_"):
                out.append(Finding("bad-env", "env.pass", f"{name} is set by the runner; it cannot be passed through"))
    cap = max_bytes(cfg)
    if cap is None:
        out.append(Finding("bad-max-bytes", "output.max_bytes",
                           f"must be a whole number of bytes, at least {MIN_OUTPUT_BYTES}"))
    return out


def pass_names(cfg: Dict[str, Any]) -> Optional[List[str]]:
    env = cfg.get("env")
    names = env.get("pass") if isinstance(env, dict) else None
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        return None
    return names


def max_bytes(cfg: Dict[str, Any]) -> Optional[int]:
    output = cfg.get("output")
    cap = output.get("max_bytes") if isinstance(output, dict) else None
    if isinstance(cap, bool) or not isinstance(cap, int) or cap < MIN_OUTPUT_BYTES:
        return None
    return cap


def config_personal_check(committed: Dict[str, Any], personal: Dict[str, Any],
                          merged: Dict[str, Any]) -> List[Finding]:
    out: List[Finding] = []
    before, after = set(pass_names(committed) or []), pass_names(merged)
    added = sorted(set(after or []) - before)
    if added:
        out.append(Finding("personal-widens-env", "env.pass",
                           f"a personal layer may drop names, not add them ({', '.join(added)}); a gate that "
                           "needs a variable names it in its spec's gate.env, which is reviewed"))
    old, new = max_bytes(committed), max_bytes(merged)
    if old is not None and new is not None and new > old:
        out.append(Finding("personal-raises-max-bytes", "output.max_bytes",
                           f"a personal layer may lower output.max_bytes, not raise it ({old} -> {new})"))
    for path, _ in config.leaves(personal):
        if path in (("notes",), ("env", "pass"), ("output", "max_bytes")):
            continue
        out.append(Finding("personal-not-allowed", config.dotted(path),
                           "a personal layer may set only env.pass (narrower) and output.max_bytes (lower)"))
    return out


class GateConfigError(Exception):
    """The gate config cannot be read or is invalid: the gate cannot run (ERROR)."""


def settings(root: str) -> Dict[str, Any]:
    """The gate config in effect for the checkout that holds the spec."""
    try:
        loaded = config.load("gate", root)
    except config.LoadError as exc:
        raise GateConfigError(str(exc))
    errs = config.errors(config_check(loaded.values))
    if errs:
        raise GateConfigError(f"gate config: {errs[0]}; see `harness config check gate`")
    return loaded.values


def gate_env(names: List[str], extra: List[str], harness: Dict[str, str],
             environ: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """The gate's whole environment: allowlisted names the caller has set, then HARNESS_*."""
    source = os.environ if environ is None else environ
    env = {n: source[n] for n in list(names) + list(extra) if n in source}
    env.update(harness)
    return env


class Capture(threading.Thread):
    """Reads one of the gate's output pipes to its end, holding only the last `cap` bytes (I11)."""

    def __init__(self, pipe: Any, cap: int):
        super().__init__(daemon=True)
        self.pipe, self.cap = pipe, cap
        self.chunks: Deque[bytes] = collections.deque()
        self.held = self.total = 0
        self.dropped_last = b""  # the last byte evicted: a newline means the first byte held starts a line

    def run(self) -> None:
        read = getattr(self.pipe, "read1", self.pipe.read)
        try:
            while True:
                chunk = read(READ_CHUNK)
                if not chunk:
                    return
                self.total += len(chunk)
                self.chunks.append(chunk)
                self.held += len(chunk)
                while self.chunks and self.held - len(self.chunks[0]) >= self.cap:
                    gone = self.chunks.popleft()
                    self.held -= len(gone)
                    self.dropped_last = gone[-1:]
        except (OSError, ValueError):
            return

    def lines(self) -> List[str]:
        raw = b"".join(list(self.chunks))
        if self.total > self.cap:
            start = len(raw) - self.cap
            before = raw[start - 1:start] if start > 0 else self.dropped_last
            raw = raw[start:]
            if before != b"\n":  # the first line kept is a fragment; at a line boundary it is whole (RV-4)
                cut = raw.find(b"\n")
                raw = raw[cut + 1:] if cut >= 0 else raw
        return raw.decode("utf-8", "replace").splitlines()

    def note(self, name: str) -> Optional[str]:
        if self.total <= self.cap:
            return None
        return (f"harness: the gate printed {self.total} bytes on {name}; only the last {self.cap} were kept "
                "(gate config output.max_bytes, I11)")


class Outcome:
    def __init__(self, code: int, detail: List[str], line: r.ResultLine, started: float,
                 task_id: Optional[str] = None, gate_exit: Optional[int] = None):
        self.code, self.detail, self.line = code, detail, line
        self.task_id, self.gate_exit = task_id, gate_exit
        self.duration_ms = int((time.monotonic() - started) * 1000)

    @property
    def result(self) -> str:
        return r.clip(str(self.line))

    def record(self) -> Dict[str, Any]:
        """The `gate` group of an evidence-log attempt record, plus what a retry needs."""
        return {"task_id": self.task_id, "gate": self.line.gate, "verdict": r.NAMES[self.code],
                "exit_code": self.code, "gate_exit": self.gate_exit, "reason": r.clip(self.line.text),
                "legacy": self.line.legacy, "duration_ms": self.duration_ms,
                "signature": r.signature(self.line.gate, r.NAMES[self.code], r.clip(self.line.text)),
                "retry_input": self.detail[-r.MAX_DETAIL:] + [self.result]}


def infra(gate: str, text: str, started: float, task_id: Optional[str] = None,
          detail: Optional[List[str]] = None, gate_exit: Optional[int] = None) -> Outcome:
    return Outcome(r.ERROR, detail or [], r.ResultLine("ERROR", gate, text, False), started, task_id, gate_exit)


def gate_name(argv0: str) -> str:
    base = os.path.basename(argv0)
    return os.path.splitext(base)[0] or "gate"


def inside(path: str, root: str) -> bool:
    return os.path.commonpath([path, root]) == root


def kill_group(proc: "subprocess.Popen[bytes]") -> None:
    """Kill the gate and everything it started; on Windows only the gate itself."""
    if os.name != "posix":
        proc.kill()
        return
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        if sig == signal.SIGTERM:
            try:
                proc.wait(timeout=KILL_GRACE_S)
            except subprocess.TimeoutExpired:
                continue


def default_export_dir(spec_path: str, task_id: str) -> str:
    """<repo holding the spec>/.harness/exports/<task-id>; the directory ignores itself in git."""
    base = find_root(os.path.dirname(spec_path)) or os.path.dirname(spec_path)
    return os.path.join(base, ".harness", "exports", task_id)


def make_export_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)
    parent = os.path.dirname(os.path.normpath(path))
    ignore = os.path.join(parent, ".gitignore")
    if os.path.basename(parent) == "exports" and not os.path.exists(ignore):
        with open(ignore, "w", encoding="utf-8") as fh:
            fh.write("*\n")


def judge(code: int, out: List[str], err: List[str], name: str, started: float, task_id: str,
          exit_map: Optional[Dict[int, str]] = None, cut: Optional[List[str]] = None) -> Outcome:
    """Turn the gate's exit code and output into a verdict (rules in the module docstring)."""
    notes: List[str] = list(cut or [])
    want, other = (out, err) if code == 0 else (err, out)
    idx = r.find_last(want)
    stream = want
    if idx is None:
        idx = r.find_last(other)
        stream = other
        if idx is not None:
            notes.append("harness: result line was on the wrong stream (PASS goes to stdout, FAIL and ERROR to stderr)")
    line = r.parse(stream[idx]) if idx is not None else None
    used = {idx}  # indices in `stream` that went into the result line
    trailing = [s.strip() for s in stream[idx + 1:] if s.strip()] if idx is not None else []
    if line and trailing and line.legacy:
        # checks/*.sh print multi-line FAIL messages; keep the whole reason in the result line
        line = line._replace(text=line.text + " " + " ".join(trailing))
        used.update(range(idx + 1, len(stream)))
    elif line and trailing:
        notes.append("harness: output continued after the result line; it should be the last line")
    rest = [s for i, s in enumerate(out) if not (stream is out and i in used)]
    rest += [s for i, s in enumerate(err) if not (stream is err and i in used)]
    detail = [s for s in rest if s.strip()]

    if exit_map and code in exit_map:
        by_code = exit_map[code]
        notes.append(f"harness: gate exited {code}; the spec's exit_map makes it {by_code} (D43)")
    else:
        by_code = r.verdict_of_code(code)
        if code not in r.NAMES:
            notes.append(f"harness: gate exited {code}; recorded as FAIL (CONTRACTS.md §2.2)")
    last = detail[-1].strip() if detail else "no output"  # the gate's own output, not the notes
    detail = (detail + notes)[-r.MAX_DETAIL:]
    if line is None:
        if by_code == "PASS":
            return infra(name, "exited 0 but printed no PASS result line; a pass needs a receipt (CONTRACTS.md §2.3)",
                         started, task_id, detail, code)
        text = r.clip(f"exit {code} with no result line; last output: {last}")
        return Outcome(r.CODES[by_code], detail, r.ResultLine(by_code, name, text, False), started, task_id, code)
    if line.verdict != by_code:
        return infra(line.gate, f"exit {code} disagrees with the result line '{r.clip(str(line), 120)}'",
                     started, task_id, detail, code)
    return Outcome(r.CODES[by_code], detail, line, started, task_id, code)


def run(spec_path: str, worktree: Optional[str] = None, export_dir: Optional[str] = None,
        environ: Optional[Dict[str, str]] = None) -> Outcome:
    """`environ` stands in for the caller's environment (selftest's canary controls)."""
    started = time.monotonic()
    spec_path = os.path.abspath(spec_path)
    try:
        f = gate_fields(read_header(spec_path), spec_path)
    except SpecError as exc:
        return infra("gate", r.clip(str(exc)), started)
    given, task_id = f["argv"][0], f["id"]
    name = f["name"] or gate_name(given)
    worktree = os.path.realpath(worktree or os.getcwd())
    if not os.path.isdir(worktree):
        return infra(name, f"worktree {worktree} is not a directory", started, task_id)
    real_spec = os.path.realpath(spec_path)
    if inside(real_spec, worktree):
        shown = spec_path if real_spec == spec_path else f"{spec_path} (real path {real_spec})"
        # the reason before the paths: a result line is cut at 300 characters, and a temp folder's path is long
        return infra(name, "the spec is inside the worktree; a worker that can edit its own spec "
                     f"can swap its gate or widen owns (D54): {shown}", started, task_id)
    argv0 = resolve_gate(given, None if os.path.isabs(given) else checkout_of(spec_path))
    if argv0 is None:
        return infra(name, f"gate.argv[0] '{given}' is relative, and the spec is not in a git checkout to "
                     "resolve it against (D53, CONTRACTS.md §2.1)", started, task_id)
    if not os.path.isfile(argv0):
        return infra(name, f"no gate at {argv0}", started, task_id)
    if not os.access(argv0, os.X_OK):
        return infra(name, f"gate {argv0} is not executable", started, task_id)
    if inside(os.path.realpath(argv0), worktree):
        return infra(name, f"the gate is inside the worktree; a worker that can edit its own gate has no gate: {argv0}",
                     started, task_id)

    try:
        cfg = settings(checkout_of(spec_path) or os.path.dirname(spec_path))
    except GateConfigError as exc:
        return infra(name, r.clip(str(exc)), started, task_id)
    cap = max_bytes(cfg) or MIN_OUTPUT_BYTES

    export_dir = os.path.abspath(export_dir or default_export_dir(spec_path, task_id))
    try:
        make_export_dir(export_dir)
    except OSError as exc:
        return infra(name, f"cannot create export dir {export_dir}: {exc.strerror}", started, task_id)
    env = gate_env(pass_names(cfg) or [], f["env"],
                   {"HARNESS_TASK_ID": task_id, "HARNESS_SPEC": spec_path,
                    "HARNESS_OWNED": "\n".join(f["owns"]), "HARNESS_EXPORT_DIR": export_dir}, environ)
    timeout = f["timeout_s"]
    try:
        proc = subprocess.Popen([argv0] + f["argv"][1:], cwd=worktree, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                start_new_session=(os.name == "posix"))
    except OSError as exc:
        return infra(name, f"cannot start {argv0}: {exc.strerror}", started, task_id)
    readers = {"stdout": Capture(proc.stdout, cap), "stderr": Capture(proc.stderr, cap)}
    for reader in readers.values():
        reader.start()
    deadline = time.monotonic() + timeout

    def left() -> float:
        return min(max(0.0, deadline - time.monotonic()), threading.TIMEOUT_MAX)

    try:
        proc.wait(timeout=left())
        for reader in readers.values():
            reader.join(left())  # a process the gate started may still hold a pipe open
        timed_out = any(reader.is_alive() for reader in readers.values())
    except subprocess.TimeoutExpired:
        timed_out = True
    except BaseException:  # Ctrl-C, or main()'s SIGTERM: the gate has a session of its own, and nobody would time it out
        kill_group(proc)
        raise
    cut = [n for n in (reader.note(stream) for stream, reader in readers.items()) if n]
    if timed_out:
        exited = proc.poll()
        kill_group(proc)
        for reader in readers.values():
            reader.join(KILL_GRACE_S)
        cut = [n for n in (reader.note(stream) for stream, reader in readers.items()) if n]
        lines = readers["stdout"].lines() + readers["stderr"].lines()
        tail = cut + [s for s in lines if s.strip()][-r.MAX_DETAIL:]
        if exited is not None:
            text = f"exited {exited} but a process it started held its output open; killed after {timeout:g}s"
        else:
            text = f"timeout after {timeout:g}s"
        return infra(name, text, started, task_id, tail)
    kill_group(proc)  # reap anything the gate left running
    return judge(proc.returncode, readers["stdout"].lines(), readers["stderr"].lines(), name, started, task_id,
                 f["exit_map"], cut)


def main(argv: List[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="harness gate", description=__doc__.splitlines()[0])
    ap.add_argument("spec", help="task spec (Markdown with a harness-spec block)")
    ap.add_argument("--worktree", help="the task's worktree, the gate's working directory (default: current directory)")
    ap.add_argument("--export-dir", help="HARNESS_EXPORT_DIR (default: <repo holding the spec>/.harness/exports/<id>)")
    ap.add_argument("--json", action="store_true", help="print the run as one JSON object")
    ap.add_argument("--max-lines", type=int, default=r.MAX_DETAIL, help="detail lines to print (default 40)")
    args = ap.parse_args(argv)
    if threading.current_thread() is threading.main_thread():  # so that run() ends the gate before this ends
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    outcome = run(args.spec, args.worktree, args.export_dir)
    if args.json:
        print(json.dumps(outcome.record()))
        return outcome.code
    stream = sys.stdout if outcome.code == r.PASS else sys.stderr
    for line in outcome.detail[-args.max_lines:] if args.max_lines > 0 else []:
        print(line, file=stream)
    print(outcome.result, file=stream)
    return outcome.code
