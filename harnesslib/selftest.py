"""`harness selftest`: run every control fixture and require each verdict and exact reason.

A gate that has only passed is not a gate. Layout (docs/CONTRACTS.md §2.4):
  harness/fixtures/<gate-name>/positive[-<slug>]/   must PASS
  harness/fixtures/<gate-name>/negative-<slug>/     must FAIL with expect.json's reason
  harness/fixtures/<gate-name>/error-<slug>/        must give ERROR (the gate could not judge)
Each case directory holds its inputs and expect.json:
  {"verdict": "FAIL", "reason_contains": "<exact text>"}
The case name and the expected verdict must agree. Any case may also pin "output_contains":
[text, ...], each in some output line, and "output_lacks": [text, ...], in none. A key the case's group does not read fails the case,
so an expectation is never skipped in silence (EXPECT_KEYS).

Ten kinds of group, by name:
  validate-<rules>   input files for `harness validate --rules <rules>`. A case that cites
                     repo files also holds repo.json; selftest builds that repo in a temp
                     directory with fixed dates, and replaces @@HEAD@@ in the inputs with its
                     HEAD commit: {"tracked": {path: text}, "untracked": {path: text},
                     "upstream_only": {path: text}, "shared": bool, "links": {path: target}
                     (made links after the commit)}. Cases without repo.json
                     run with no repo, so the real checkout never leaks in.
  hook-<name>        `harness hook <name>` with input.json on stdin (@@PROJECT@@ replaced)
                     in a copy of project/; expect.json may also pin "exit", "notes_contains"
                     (text in the project's .harness/notes/hooks.jsonl), "no_notes": true, and
                     "mac_contains" (text the mac channel sent; a stub stands in for osascript,
                     and every hook process selftest starts gets a stub, so no banner appears),
                     "no_mac": true (the mac channel sent nothing), and "context_contains"
                     (text in what the hook passes to the model). personal/, if present, is
                     the personal config layer (HARNESS_CONFIG_HOME).
  log                `harness log` run in a throwaway opted-in repo (.harness/project.json is
                     {"project": "fixture"}) holding before/'s files. cmd.json: {"argv": [...],
                     "env": {...}, "stdin": "...", "identity": {...} or null (no file),
                     "opted_in": false, "linked_worktree": true, "personal": {file: object}
                     (personal config layer files), "keychain": {"key": "...", "exit": 0},
                     "server": {"status": 200, "body": {...}, "location": "..."}, "repo":
                     {"untracked": ..., "links": ...} as for repo.json}; @@CASE@@ in
                     argv is the case's copy. No log control reads the real Keychain or the
                     network: a stub stands in for security(1) (it fails as "not found" unless
                     "keychain" gives a key), and HARNESS_KEY_URL points at a loopback server
                     ("server") or a closed port. When "keychain" gives a key, the case FAILs if
                     that key appears in any output or any file in the repo afterwards, or if a
                     request reached the server without it as the bearer; expect.json may pin
                     "requests" (the paths the server was asked for, in order) and
                     "keychain_argv" (the arguments the stub was given). Fixed: HARNESS_NOW 2026-10-24T20:00:00-07:00, no swap, session
                     abcdef12-.... expect.json may pin "file" (the log file written),
                     "record" (a subset of the record written) and "record_lacks" (keys the
                     record written must not have). A run that does not PASS must
                     leave every .harness/log file byte-identical; a PASS adds exactly one line.
  scoreboard         `harness scoreboard` over logs/ (copied to .harness/log/), run as text and
                     as --json, which must agree on the verdict; local.json, if present,
                     is the personal registry layer (reset times and pace, D48). expect.json may pin
                     "output_contains" (text lines) and "json": [[path, value], ...].
  registry           `harness registry` with --root at a throwaway project holding project/'s
                     files (its .harness/registry.json, prompts, .claude/agents). The harness
                     layer is base.json if present, else the real harnesslib/policy/registry.json
                     (so the shipped registry is itself a control); the personal layer is
                     local.json or absent. cmd.json: {"argv": [...]}
                     (default ["show"]), "base_missing": true (no harness layer),
                     "now": an ISO time (default REGISTRY_NOW). Fixed: HARNESS_NOW, so
                     the age of a price is counted from the case's clock, never the
                     day the selftest runs. A "now" that is not an ISO time is a
                     wrong case: the tool would fall back to the real clock.
                     expect.json may pin "files": {path: text it contains, or null for
                     absent}. A run that does not PASS must change no file.
  content            `harness content` with --root at a throwaway project holding project/'s
                     files (links kept as links); personal/ is the personal layer, where the
                     terms are. cmd.json: {"argv": [...]} (default ["check"]), "cwd": the
                     folder under the project it runs in, "git": true (the project is made a
                     checkout and committed; "message", "author_email", "committer_email"
                     set that commit's), "untracked": {path: text} written after the commit,
                     "second_commit": {"remove": [paths], "write": {path: text}, "message":
                     "..."}, "tag_message": an annotated tag `v1` with that message, "steps":
                     then in order {"write": {path: text}}, {"remove": [paths]}, {"git":
                     [args]}, {"commit": "message"} (everything, as a commit), {"shallow":
                     true} (the checkout marked as a clone of depth 1); "never_printed":
                     strings the output must not hold, besides the layers' own. Run as
                     text and as --json, which must agree; expect.json may pin "json". No
                     run may print a term of the case, whatever its verdict, and none may
                     change a file.
  config             `harness config` with --root at a throwaway project holding project/'s
                     files; personal/ is the personal layer, policy/ overlays a copy of the
                     real harnesslib/policy/. cmd.json: {"argv": [...]} (default ["check"]).
                     expect.json may pin "output_contains" and "json": [[path, value], ...]
                     (in the --json output, run as well). A run must change no file.
                     Fixed: HARNESS_NOW (REGISTRY_NOW), as for lint: each loads the
                     shipped registry and so reads the age of its prices.

  lint               `harness lint` with --root at a throwaway project holding project/'s files
                     (@@PROJECT@@ in them replaced by its path; file modes kept, so a gate stays
                     executable); personal/ and policy/ as for config. cmd.json: {"argv": [...]}
                     (default [], the task folder and the lane files; @@PROJECT@@ replaced),
                     "cwd": the folder under the project lint runs in (default the project),
                     "git": [folders under the project to make git checkouts]. Run as
                     text and as --json, which must agree; expect.json may pin "json". A run must
                     change no file.

No control ever reads the real personal layer: selftest points HARNESS_CONFIG_HOME at an
empty directory for the whole run, and a case's own personal layer replaces it.
  module             probe.py run with the harness on its path, calling harness functions directly
                     for what no command reaches: in-memory callers, and how much a running
                     capture holds (RV-5, RV-6). It prints its result line last and exits 0, 1 or 3.
  anything else      a gate script, run by `harness gate`: the case's `gate` file is copied
                     outside the worktree; worktree/ (or repo.json) becomes the worktree;
                     spec.md (@@GATE@@, @@WORKTREE@@ replaced) or a default spec with
                     expect.json's "timeout_s". checkout/, if present, becomes a git checkout
                     beside the worktree (scripts in it and in worktree/ made executable) and
                     the spec goes to its docs/tasks/000-fixture.md, so a repo-relative
                     gate.argv[0] resolves there (D53). expect.json's "spec_at" moves the spec:
                     "worktree", "link-into-worktree" (a symlink outside, the file inside; D54)
                     or "beside-worktree" (a sibling folder whose name starts with the
                     worktree's). expect.json's "environ" adds variables to the caller's
                     environment for the run (a canary the gate must not see, F01); a
                     checkout's .harness/gate.json is the gate config's project layer. expect.json may also pin "max_duration_s",
                     "detail_lines", and "pids_file": a worktree file where the gate wrote the
                     PIDs of processes it started, each of which must be gone after the run.
                     A gate stopped before it wrote that file tested nothing (on macOS a process
                     start can stall past 1s under load, 2026-11-04): the case runs again, up to
                     PIDS_TRIES runs in all, says so in its line, and is BAD if the file is
                     still missing.

Every validate and gate case is also run through the hook adapter in report and enforce
modes, and must carry the same verdict there as on the command line (B1's done-when).
Validate cases go through a real `harness hook post-tool-use-validate` process; a
multi-file case is skipped there, because the hook validates only the file just written.

Pattern ported from muster/tests/lint_controls.py (the author's own, 2026-09-02; D8):
each negative control asserts its specific reason, not merely that something failed.
"""
from __future__ import annotations

import contextlib
import http.server
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from typing import Dict, Iterator, List, Optional, Set, Tuple

from harnesslib import controls
from harnesslib import gate as g
from harnesslib import hook as h
from harnesslib import result as r
from harnesslib import validate as v
from harnesslib.content import GIT_DROPPED

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))  # holds policy/ and rules/
HARNESS_DIR = os.path.dirname(PACKAGE_DIR)  # what a child process needs on its path to import this copy
FIXTURES_DIR = os.path.join(HARNESS_DIR, "fixtures")  # a checkout's controls and launcher; an installed copy
HARNESS_BIN = os.path.join(HARNESS_DIR, "bin", "harness")  # has neither as files: controls_here() sets both
CONTROLS_FROM = "the checkout"
LAUNCHER = """#!/usr/bin/env python3
# Written by `harness selftest` in an installed copy, which has no bin/harness. Runs that same copy.
import sys

if {import_dir!r} not in sys.path:  # last, as an installed package is: what lies beside it must not hide the standard library
    sys.path.append({import_dir!r})

from harnesslib.cli import main  # noqa: E402

sys.exit(main(sys.argv[1:]))
"""
CHECKED_MODES = ("report", "enforce")
DEFAULT_SPEC = """# 000-fixture

```harness-spec
{"spec_version": 1, "id": "000-fixture", "family": "code", "task_type": "fixture", "status": "open",
 "owns": ["owned.txt"], "gate": {"argv": ["@@GATE@@"], "timeout_s": @@TIMEOUT@@}}
```
"""


class Run:
    """What one case produced: its verdict and output, and the hook adapter's verdict per mode."""

    def __init__(self, verdict: str, lines: List[str], result: str):
        self.verdict, self.lines, self.result = verdict, lines, result
        self.adapter: Dict[str, str] = {}
        self.adapter_skipped: Optional[str] = None
        self.problems: List[str] = []
        self.notes: List[str] = []  # shown on the case's ok line


def write_files(root: str, files: Dict[str, str]) -> None:
    for rel, text in files.items():
        full = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)


def build_repo(spec: Dict[str, object], root: str) -> str:
    """A throwaway repo with fixed identity and dates; returns HEAD's sha."""
    env = dict(os.environ, GIT_AUTHOR_NAME="fixture", GIT_AUTHOR_EMAIL="fixture@invalid",
               GIT_COMMITTER_NAME="fixture", GIT_COMMITTER_EMAIL="fixture@invalid",
               GIT_AUTHOR_DATE="2026-01-01T00:00:00+0000", GIT_COMMITTER_DATE="2026-01-01T00:00:00+0000")

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", root] + list(args), env=env, check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.decode().strip()

    os.makedirs(root)
    git("init", "-q")
    git("checkout", "-q", "-b", "main")
    tracked = dict(spec.get("tracked", {}))  # type: ignore[arg-type]
    if spec.get("shared"):
        tracked[".harness/project.json"] = json.dumps({"shared": True})
    write_files(root, tracked or {"README.md": "fixture\n"})
    git("add", "-A")
    git("commit", "-q", "-m", "fixture")
    head = git("rev-parse", "HEAD")
    if spec.get("upstream_only"):
        write_files(root, spec["upstream_only"])  # type: ignore[arg-type]
        git("add", "-A")
        git("commit", "-q", "-m", "upstream")
        git("update-ref", "refs/remotes/origin/main", "HEAD")
        git("remote", "add", "origin", "https://example.invalid/fixture.git")
        git("config", "branch.main.merge", "refs/heads/main")
        git("config", "branch.main.remote", "origin")
        git("reset", "-q", "--hard", head)
    write_files(root, spec.get("untracked", {}))  # type: ignore[arg-type]
    for rel, target in dict(spec.get("links", {})).items():  # type: ignore[arg-type]  # made a link after the commit (D105, LF-5)
        full = os.path.join(root, *rel.split("/"))
        if os.path.lexists(full):
            os.remove(full)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        os.symlink(target, full)
    return head



def expected_from_name(case: str) -> Optional[str]:
    if case == "positive" or case.startswith("positive-"):
        return "PASS"
    if case.startswith("negative-"):
        return "FAIL"
    if case.startswith("error-"):
        return "ERROR"
    return None


def mac_stub(tmp: str) -> Tuple[str, str]:
    """A stand-in for osascript that records its first argument; returns (command, output file)."""
    out = os.path.join(tmp, "mac-notified.txt")
    cmd = os.path.join(tmp, "mac-notify-stub")
    with open(cmd, "w", encoding="utf-8") as fh:
        fh.write(f"#!/bin/sh\nprintf '%s\\n' \"$1\" >> '{out}'\n")
    os.chmod(cmd, 0o755)
    return cmd, out


def hook_process(name: str, stdin_text: str, cwd: str, mac_cmd: str = "/usr/bin/true",
                 home: Optional[str] = None) -> Tuple[h.HookOutput, int]:
    """Run `harness hook <name>` as Claude Code would; returns its output and wall time in ms."""
    env = dict(os.environ, HARNESS_MAC_NOTIFY_CMD=mac_cmd)
    if home:
        env["HARNESS_CONFIG_HOME"] = home
    env.pop("CLAUDE_PROJECT_DIR", None)
    t0 = time.monotonic()
    p = subprocess.run([sys.executable, HARNESS_BIN, "hook", name], input=stdin_text.encode(), cwd=cwd,
                       env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ms = int((time.monotonic() - t0) * 1000)
    return (p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")), ms


def context_of(stdout: str) -> str:
    """What a hook's JSON output passes to the model (additionalContext), or ''."""
    try:
        ctx = json.loads(stdout).get("hookSpecificOutput", {}).get("additionalContext", "")
    except (ValueError, AttributeError):
        return ""
    return ctx if isinstance(ctx, str) else ""


def check_error_reaches_model(run: "Run", mode: str, stdout: str) -> None:
    if run.verdict == "ERROR" and h.ERROR_LINE not in context_of(stdout):
        run.problems.append(f"{mode} ERROR did not reach the model framed as not its fault (D38)")


def write_hook_config(project: str, mode: str, rules: str) -> None:
    path = os.path.join(project, ".harness", "project.json")
    cfg: Dict[str, object] = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            cfg = json.load(fh)
    cfg["hooks"] = {"post-tool-use-validate": {"mode": mode, "outputs": [{"glob": "*", "rules": rules}]}}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh)


def run_validate(gate: str, case_dir: str, tmp: str, timings: List[int]) -> Run:
    rules = gate[len("validate-"):]
    names = sorted(f for f in os.listdir(case_dir) if f not in ("expect.json", "repo.json"))
    root = None
    head = ""
    if os.path.exists(os.path.join(case_dir, "repo.json")):
        with open(os.path.join(case_dir, "repo.json"), encoding="utf-8") as fh:
            spec = json.load(fh)
        root = os.path.join(tmp, "repo")
        head = build_repo(spec, root)
    texts: Dict[str, bytes] = {}  # bytes, so a case can hold a file that is not UTF-8 (I06)
    inputs = []
    for name in names:
        with open(os.path.join(case_dir, name), "rb") as fh:
            texts[name] = fh.read().replace(b"@@HEAD@@", head.encode()) if root else fh.read()
        dest = os.path.join(tmp, name)
        with open(dest, "wb") as fh:
            fh.write(texts[name])
        inputs.append(dest)
    code, lines, result = v.validate(inputs, rules, root=root, discover_root=False)
    run = Run(r.verdict_of_code(code), lines, result)

    if len(inputs) != 1:
        run.adapter_skipped = "multi-file case (cross-lane check); the hook validates one file"
        return run
    project = root or os.path.join(tmp, "project")
    os.makedirs(project, exist_ok=True)
    target = os.path.join(project, names[0])
    with open(target, "wb") as fh:
        fh.write(texts[names[0]])
    for mode in CHECKED_MODES:
        write_hook_config(project, mode, rules)
        payload = {"hook_event_name": "PostToolUse", "cwd": project, "tool_name": "Write",
                   "tool_input": {"file_path": target}}
        out, ms = hook_process("post-tool-use-validate", json.dumps(payload), project)
        timings.append(ms)
        run.adapter[mode] = h.read_back(*out)
        check_error_reaches_model(run, mode, out[1])
        if mode == "enforce" and run.verdict == "FAIL" and out[0] != 2:
            run.problems.append(f"enforce FAIL exited {out[0]}, not 2")
    return run


def run_hook(gate: str, case_dir: str, tmp: str, expect: Dict[str, object], timings: List[int]) -> Run:
    project = os.path.join(tmp, "project")
    if os.path.isdir(os.path.join(case_dir, "project")):
        shutil.copytree(os.path.join(case_dir, "project"), project)
    else:
        os.makedirs(project)
    with open(os.path.join(case_dir, "input.json"), encoding="utf-8") as fh:
        stdin_text = fh.read().replace("@@PROJECT@@", project)
    mac_cmd, mac_out = mac_stub(tmp)
    home = None
    if os.path.isdir(os.path.join(case_dir, "personal")):
        home = os.path.join(tmp, "home")
        shutil.copytree(os.path.join(case_dir, "personal"), home)
    (code, out, err), ms = hook_process(gate[len("hook-"):], stdin_text, project, mac_cmd, home)
    timings.append(ms)
    run = Run(h.read_back(code, out, err), [s for s in (out + err).splitlines() if s.strip()], f"exit {code}")
    if "exit" in expect and code != expect["exit"]:
        run.problems.append(f"exit {code}, expected {expect['exit']}")
    notes_path = os.path.join(project, h.NOTES_FILE)
    notes = open(notes_path, encoding="utf-8").read() if os.path.exists(notes_path) else None
    if expect.get("no_notes") and notes is not None:
        run.problems.append(f"{h.NOTES_FILE} written for a silent hook")
    want = expect.get("notes_contains")
    if want and (notes is None or str(want) not in notes):
        run.problems.append(f"{h.NOTES_FILE} lacks '{want}'" + ("" if notes else " (no file)"))
    want = expect.get("mac_contains")
    if want:
        # The mac channel is started and not waited for. Wait for the text, not the file: the
        # stub's `>>` creates the file before printf writes it, and on macOS a process start
        # can stall past 1s under load (2026-11-04). Exits as soon as the text arrives.
        deadline, sent = time.monotonic() + 5, ""
        while str(want) not in sent and time.monotonic() < deadline:
            time.sleep(0.05)
            sent = open(mac_out, encoding="utf-8").read() if os.path.exists(mac_out) else ""
        if str(want) not in sent:
            run.problems.append(f"mac channel did not send '{want}'")
    if expect.get("no_mac"):
        time.sleep(0.3)  # the mac channel is started and not waited for
        if os.path.exists(mac_out):
            run.problems.append("mac channel sent a notification; expected none")
    want = expect.get("context_contains")
    if want and str(want) not in context_of(out):
        run.problems.append(f"model context lacks '{want}'")
    return run


def _is_zombie(pid: int) -> bool:
    """Linux only: state 'Z' in /proc/<pid>/stat. Elsewhere, or if unreadable, False (unchanged behaviour)."""
    try:
        with open(f"/proc/{pid}/stat", "rb") as f:
            stat = f.read()
    except OSError:
        return False
    # Fields are "pid (comm) state ..."; comm may hold spaces or parens, so split after the last ")".
    return stat[stat.rfind(b")") + 1 :].split()[:1] == [b"Z"]


def alive(pid: int, wait_s: float = 1.0) -> bool:
    """True if pid still runs after wait_s (a killed process may take a moment to be reaped)."""
    deadline = time.monotonic() + wait_s
    while True:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        # os.kill(pid, 0) also succeeds for a zombie: a killed process whose parent has not
        # reaped it (PID 1 in some containers never reaps orphans). A zombie is gone.
        if _is_zombie(pid):
            return False
        if time.monotonic() > deadline:
            return True
        time.sleep(0.05)


def make_scripts_executable(root: str) -> None:
    for dirpath, _, names in os.walk(root):
        for name in names:
            path = os.path.join(dirpath, name)
            with open(path, "rb") as fh:
                if fh.read(2) == b"#!":
                    os.chmod(path, 0o755)


SPEC_PLACES = ("checkout", "worktree", "link-into-worktree", "beside-worktree")


PIDS_TRIES = 3     # runs of a pids_file case whose gate never wrote the file (an unmet precondition)
PIDS_PAUSE_S = 1   # between those runs: the stalls come in bursts


def run_gate(case_dir: str, tmp: str, expect: Dict[str, object]) -> Run:
    worktree = os.path.join(tmp, "worktree")
    outside = os.path.join(tmp, "outside")
    checkout = os.path.join(tmp, "checkout")
    os.makedirs(outside)
    if os.path.isdir(os.path.join(case_dir, "checkout")):
        shutil.copytree(os.path.join(case_dir, "checkout"), checkout)
        subprocess.run(["git", "init", "-q", checkout], check=True, stdin=subprocess.DEVNULL)
        make_scripts_executable(checkout)
    if os.path.exists(os.path.join(case_dir, "repo.json")):
        with open(os.path.join(case_dir, "repo.json"), encoding="utf-8") as fh:
            build_repo(json.load(fh), worktree)
    else:
        os.makedirs(worktree)
    if os.path.isdir(os.path.join(case_dir, "worktree")):
        shutil.copytree(os.path.join(case_dir, "worktree"), worktree, dirs_exist_ok=True)
        make_scripts_executable(worktree)
    gate_path = os.path.join(outside, "gate")
    for src, dest in ((os.path.join(case_dir, "gate"), gate_path),
                      (os.path.join(worktree, "gate"), os.path.join(worktree, "gate"))):
        if os.path.exists(src):
            if src != dest:
                shutil.copy(src, dest)
            os.chmod(dest, 0o755)
    spec_file = os.path.join(case_dir, "spec.md")
    if os.path.exists(spec_file):
        with open(spec_file, encoding="utf-8") as fh:
            text = fh.read()
    else:
        text = DEFAULT_SPEC.replace("@@TIMEOUT@@", str(expect.get("timeout_s", 10)))
    place = expect.get("spec_at", "checkout" if os.path.isdir(checkout) else None)
    spec_path = {"checkout": os.path.join(checkout, "docs", "tasks", "000-fixture.md"),
                 "worktree": os.path.join(worktree, "spec.md"),
                 "link-into-worktree": os.path.join(worktree, "spec.md"),
                 "beside-worktree": worktree + "-specs/spec.md"}.get(str(place), os.path.join(tmp, "spec.md"))
    if place is not None and place not in SPEC_PLACES:
        raise ValueError(f"spec_at {place!r} is not one of {', '.join(SPEC_PLACES)}")
    os.makedirs(os.path.dirname(spec_path), exist_ok=True)
    with open(spec_path, "w", encoding="utf-8") as fh:
        fh.write(text.replace("@@GATE@@", gate_path).replace("@@WORKTREE@@", worktree))
    if place == "link-into-worktree":  # the spec's path is outside the worktree, its real path inside
        os.symlink(spec_path, os.path.join(tmp, "spec.md"))
        spec_path = os.path.join(tmp, "spec.md")

    # "environ": variables added to the caller's environment for this run, such as a canary
    # that must never reach the gate (F01)
    environ = dict(os.environ, **{str(k): str(v) for k, v in dict(expect.get("environ") or {}).items()})
    pids_file = os.path.join(worktree, str(expect.get("pids_file", "")))
    unmet = 0
    for attempt in range(1, PIDS_TRIES + 1):
        outcome = g.run(spec_path, worktree, os.path.join(tmp, "exports"), environ)
        if not expect.get("pids_file") or os.path.exists(pids_file) or attempt == PIDS_TRIES:
            break
        # The gate was stopped before it wrote its PIDs, so the process-group check had nothing
        # to check: an unmet precondition, not a verdict. Run it again, visibly.
        unmet += 1
        time.sleep(PIDS_PAUSE_S)
    run = Run(r.NAMES[outcome.code], outcome.detail, outcome.result)
    if unmet:
        run.notes.append(f"retried {unmet}x: a run was stopped before the gate wrote {expect['pids_file']}")
    limit = expect.get("max_duration_s")
    if isinstance(limit, (int, float)) and outcome.duration_ms > limit * 1000:
        run.problems.append(f"took {outcome.duration_ms} ms, limit {limit}s")
    if expect.get("pids_file") and not os.path.exists(pids_file):
        run.problems.append(f"the gate never wrote {expect['pids_file']} in {PIDS_TRIES} runs, so the processes "
                            "it started could not be checked")
    elif expect.get("pids_file"):
        with open(pids_file, encoding="utf-8") as fh:
            pids = [int(p) for p in fh.read().split()]
        if not pids:
            run.problems.append(f"{expect['pids_file']} is empty")
        survivors = [p for p in pids if alive(p)]
        if survivors:
            run.problems.append(f"process(es) {survivors} started by the gate still running")
    if "detail_lines" in expect and len(outcome.detail) != expect["detail_lines"]:
        run.problems.append(f"{len(outcome.detail)} detail lines, expected {expect['detail_lines']}")
    for mode in CHECKED_MODES:
        adapted = h.adapt("PostToolUse", mode, outcome.code, outcome.detail, outcome.result)
        run.adapter[mode] = h.read_back(*adapted)
        check_error_reaches_model(run, mode, adapted[1])
    return run


LOG_ENV_CLEARED = ("HARNESS_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "CLAUDECODE", "CLAUDE_EFFORT",
                   "HARNESS_IDENTITY", "HARNESS_NOW", "HARNESS_SWAP_USED_MB", "HARNESS_POLICY_DIR")
FIXTURE_IDENTITY = {"actor": "Alex", "machine": "dev-host", "plan": {"provider": "anthropic", "plan": "max"}}


def personal_home(tmp: str, files: Optional[Dict[str, object]] = None) -> str:
    """A personal config layer directory for one case, holding files (name: JSON object)."""
    home = os.path.join(tmp, "home")
    os.makedirs(home, exist_ok=True)
    for name, data in (files or {}).items():
        with open(os.path.join(home, name), "w", encoding="utf-8") as fh:
            json.dump(data, fh)
    return home


def fixture_env(tmp: str, extra: Dict[str, str], identity: object,
                personal: Optional[Dict[str, object]] = None) -> Dict[str, str]:
    """The real session's ids, identity, personal layer and clock never leak into a control."""
    env = {k: val for k, val in os.environ.items() if k not in LOG_ENV_CLEARED}
    env.update(HARNESS_NOW="2026-10-24T20:00:00-07:00", HARNESS_SWAP_USED_MB="none",
               HARNESS_SESSION_ID="abcdef12-0000-4000-8000-000000000000",
               HARNESS_IDENTITY=os.path.join(tmp, "identity.json"),
               HARNESS_CONFIG_HOME=personal_home(tmp, personal))
    if identity is not None:
        with open(env["HARNESS_IDENTITY"], "w", encoding="utf-8") as fh:
            json.dump(identity, fh)
    env.update(extra)
    return env


def snapshot(root: str) -> Dict[str, bytes]:
    out = {}
    folder = os.path.join(root, ".harness", "log")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        with open(os.path.join(folder, name), "rb") as fh:
            out[name] = fh.read()
    return out


def subset(want: object, got: object) -> bool:
    if isinstance(want, dict):
        return isinstance(got, dict) and all(k in got and subset(val, got[k]) for k, val in want.items())
    return want == got


KEYCHAIN_STUB = """#!/bin/sh
printf '%s\\n' "$@" > "$0.argv"
[ -n "$STUB_KEY" ] && printf '%s\\n' "$STUB_KEY"
exit "$STUB_EXIT"
"""


def keychain_stub(tmp: str, spec: Optional[Dict[str, object]]) -> Tuple[str, Dict[str, str]]:
    """A stand-in for security(1): prints the case's key, or fails as "not found" (exit 44)."""
    path = os.path.join(tmp, "security-stub")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(KEYCHAIN_STUB)
    os.chmod(path, 0o755)
    spec = spec or {}
    return path, {"HARNESS_KEYCHAIN_CMD": path, "STUB_KEY": str(spec.get("key", "")),
                  "STUB_EXIT": str(spec.get("exit", 0 if spec.get("key") else 44))}


class KeyServer:
    """A loopback server answering every GET with the case's status, body and Location."""

    def __init__(self, spec: Dict[str, object], key: Optional[str]):
        self.requests: List[Tuple[str, bool]] = []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                outer.requests.append((self.path, self.headers.get("Authorization") == f"Bearer {key}"))
                body = json.dumps(spec.get("body", {})).encode()
                self.send_response(int(spec.get("status", 200)))  # type: ignore[arg-type]
                if spec.get("location"):
                    self.send_header("Location", str(spec["location"]))
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: object) -> None:
                pass

        class Server(http.server.ThreadingHTTPServer):
            def server_bind(self) -> None:  # HTTPServer's own calls getfqdn, a lookup macOS asks about
                http.server.socketserver.TCPServer.server_bind(self)  # type: ignore[attr-defined]
                self.server_name, self.server_port = "127.0.0.1", self.server_address[1]

        self.httpd = Server(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def closed_port() -> str:
    import socket

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{sock.getsockname()[1]}/api/v1/key"


def tree_holds(root: str, needle: bytes) -> List[str]:
    found = []
    for dirpath, _, names in os.walk(root):
        for name in names:
            path = os.path.join(dirpath, name)
            try:
                with open(path, "rb") as fh:
                    if needle in fh.read():
                        found.append(os.path.relpath(path, root))
            except OSError:
                pass
    return found


def run_log(case_dir: str, tmp: str, expect: Dict[str, object]) -> Run:
    with open(os.path.join(case_dir, "cmd.json"), encoding="utf-8") as fh:
        cmd = json.load(fh)
    key = (cmd.get("keychain") or {}).get("key")
    server = KeyServer(cmd["server"], key) if cmd.get("server") else None
    try:
        return log_case(cmd, case_dir, tmp, expect, key, server)
    finally:
        if server:
            server.close()


def log_case(cmd: Dict[str, object], case_dir: str, tmp: str, expect: Dict[str, object],
             key: Optional[str], server: Optional[KeyServer]) -> Run:
    case_copy = os.path.join(tmp, "case")
    shutil.copytree(case_dir, case_copy)
    root = os.path.join(tmp, "repo")
    tracked = {".harness/project.json": json.dumps({"project": "fixture"})} if cmd.get("opted_in", True) else {}
    build_repo(dict(cmd.get("repo") or {}, tracked=tracked), root)  # type: ignore[arg-type]  # "repo": untracked files, links
    if os.path.isdir(os.path.join(case_dir, "before")):
        shutil.copytree(os.path.join(case_dir, "before"), root, dirs_exist_ok=True)
    cwd = root
    if cmd.get("linked_worktree"):
        cwd = os.path.join(tmp, "lane")
        subprocess.run(["git", "-C", root, "worktree", "add", "-q", "-b", "lane", cwd], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    stub, stub_env = keychain_stub(tmp, cmd.get("keychain"))  # type: ignore[arg-type]
    seams = dict(stub_env, HARNESS_KEY_URL=server.url + "/api/v1/key" if server else closed_port())
    env = fixture_env(tmp, dict(seams, **cmd.get("env", {})), cmd.get("identity", FIXTURE_IDENTITY),  # type: ignore[arg-type]
                      cmd.get("personal"))  # type: ignore[arg-type]
    before = {c: snapshot(c) for c in {root, cwd}}
    argv = [a.replace("@@CASE@@", case_copy) for a in cmd["argv"]]  # type: ignore[union-attr]
    p = subprocess.run([sys.executable, HARNESS_BIN, "log"] + argv, input=str(cmd.get("stdin", "")).encode(),
                       cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    lines = [s for s in (p.stdout + p.stderr).decode("utf-8", "replace").splitlines() if s.strip()]
    run = Run(r.verdict_of_code(p.returncode), lines, lines[-1] if lines else f"exit {p.returncode}")
    if key:  # D68: the key never leaves memory
        if key.encode() in p.stdout + p.stderr:
            run.problems.append("the Keychain key appears in the output")
        leaked = tree_holds(root, key.encode()) + ([] if cwd == root else tree_holds(cwd, key.encode()))
        if leaked:
            run.problems.append(f"the Keychain key appears in {', '.join(leaked)}")
        if server and not all(ok for _, ok in server.requests):
            run.problems.append("a request reached the server without the key as its bearer")
    if "requests" in expect and [path for path, _ in (server.requests if server else [])] != expect["requests"]:
        run.problems.append(f"server was asked for {[path for path, _ in (server.requests if server else [])]}, "
                            f"expected {expect['requests']}")
    if "keychain_argv" in expect:
        try:
            got = open(stub + ".argv", encoding="utf-8").read().splitlines()
        except OSError:
            got = None
        if got != expect["keychain_argv"]:
            run.problems.append(f"the Keychain stub was given {got}, expected {expect['keychain_argv']}")
    after = {c: snapshot(c) for c in before}
    changed = [(c, name) for c in before for name in set(before[c]) | set(after[c])
               if before[c].get(name) != after[c].get(name)]
    if run.verdict != "PASS":
        if changed:
            run.problems.append(f"{run.verdict} but changed {[n for _, n in changed]}; nothing may be written")
        return run
    if len(changed) != 1:
        run.problems.append(f"PASS changed {len(changed)} log files, expected 1")
        return run
    c, name = changed[0]
    old, new = before[c].get(name, b""), after[c][name]
    added = new[len(old):].decode("utf-8").splitlines() if new.startswith(old) else []
    added = [a for a in added if a.strip()]
    if len(added) != 1:
        run.problems.append(f"PASS should append exactly one line to {name}, appended {len(added)} or rewrote it")
        return run
    if "file" in expect and name != expect["file"]:
        run.problems.append(f"wrote {name}, expected {expect['file']}")
    if "record" in expect and not subset(expect["record"], json.loads(added[0])):
        run.problems.append(f"record written does not contain {json.dumps(expect['record'])}: {added[0][:200]}")
    for key in expect.get("record_lacks") or []:  # type: ignore[union-attr]
        if key in json.loads(added[0]):
            run.problems.append(f"record written has '{key}', which this case says it must not")
    return run


def lookup(data: object, path: List[str]) -> object:
    for key in path:
        if isinstance(data, list) and isinstance(key, int):
            data = data[key] if -len(data) <= key < len(data) else "<missing>"
        elif isinstance(data, dict) and key in data:
            data = data[key]
        else:
            return "<missing>"
    return data


def run_module(case_dir: str, tmp: str) -> Run:
    env = dict(os.environ, HARNESS_CONFIG_HOME=personal_home(tmp))
    if CONTROLS_FROM == "the checkout":  # an installed copy is found as it is, after the standard library
        env["PYTHONPATH"] = HARNESS_DIR
    p = subprocess.run([sys.executable, os.path.join(case_dir, "probe.py")], cwd=tmp, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    lines = [s for s in (p.stdout + p.stderr).decode("utf-8", "replace").splitlines() if s.strip()]
    return Run(r.verdict_of_code(p.returncode), lines, lines[-1] if lines else f"exit {p.returncode}")


def run_scoreboard(case_dir: str, tmp: str, expect: Dict[str, object]) -> Run:
    root = os.path.join(tmp, "repo")
    os.makedirs(os.path.join(root, ".harness"))
    if os.path.isdir(os.path.join(case_dir, "project")):  # committed layers for this case, e.g. .harness/registry.json
        shutil.copytree(os.path.join(case_dir, "project"), root, dirs_exist_ok=True)
    if os.path.isdir(os.path.join(case_dir, "logs")):
        shutil.copytree(os.path.join(case_dir, "logs"), os.path.join(root, ".harness", "log"))
    env = fixture_env(tmp, {}, None)
    if os.path.exists(os.path.join(case_dir, "local.json")):  # a personal registry layer for this case
        shutil.copy(os.path.join(case_dir, "local.json"), os.path.join(env["HARNESS_CONFIG_HOME"], "registry.json"))
    outs = []
    for extra in ([], ["--json"]):
        p = subprocess.run([sys.executable, HARNESS_BIN, "scoreboard", "--root", root] + extra,
                           cwd=tmp, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        outs.append((p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")))
    (code, text), (jcode, jtext) = outs
    lines = [s for s in text.splitlines() if s.strip()]
    run = Run(r.verdict_of_code(code), lines, lines[-1] if lines else f"exit {code}")
    if jcode != code:
        run.problems.append(f"--json exited {jcode}, text exited {code}")
    if expect.get("json"):
        try:
            data = json.loads(jtext.splitlines()[0])
        except (ValueError, IndexError):
            run.problems.append(f"--json printed no JSON object: {jtext[:120]}")
            return run
        for path, value in expect["json"]:  # type: ignore[union-attr]
            got = lookup(data, path)
            if got != value:
                run.problems.append(f"json {path}: {json.dumps(got)}, expected {json.dumps(value)}")
    return run


# One day after the newest price_checked in the shipped registry. The shipped registry is itself a control, and
# its prices are older each day: on the real clock a case that counts price-stale warnings passed until
# 2026-12-12 and failed from 2026-12-13, with no change to any file. Every runner whose command loads the
# shipped registry sets it (registry, config, lint); log and scoreboard have clocks of their own.
REGISTRY_NOW = "2026-11-13T12:00:00-08:00"


def run_registry(case_dir: str, tmp: str, expect: Dict[str, object]) -> Run:
    root = os.path.join(tmp, "project")
    os.makedirs(root)
    if os.path.isdir(os.path.join(case_dir, "project")):
        shutil.copytree(os.path.join(case_dir, "project"), root, dirs_exist_ok=True)
    env = {k: val for k, val in os.environ.items() if k != "HARNESS_POLICY_DIR"}
    env["HARNESS_CONFIG_HOME"] = personal_home(tmp)
    if os.path.exists(os.path.join(case_dir, "local.json")):
        shutil.copy(os.path.join(case_dir, "local.json"), os.path.join(env["HARNESS_CONFIG_HOME"], "registry.json"))
    if os.path.exists(os.path.join(case_dir, "base.json")):
        env["HARNESS_POLICY_DIR"] = os.path.join(tmp, "policy")
        os.makedirs(env["HARNESS_POLICY_DIR"])
        shutil.copy(os.path.join(case_dir, "base.json"), os.path.join(env["HARNESS_POLICY_DIR"], "registry.json"))
    cmd: Dict[str, object] = {"argv": ["show"]}
    if os.path.exists(os.path.join(case_dir, "cmd.json")):
        with open(os.path.join(case_dir, "cmd.json"), encoding="utf-8") as fh:
            cmd = json.load(fh)
    if cmd.get("base_missing"):
        env["HARNESS_POLICY_DIR"] = os.path.join(tmp, "no-policy")
    env["HARNESS_NOW"] = str(cmd.get("now", REGISTRY_NOW))  # set after the copy of os.environ: the caller's clock never leaks in
    try:
        datetime.fromisoformat(env["HARNESS_NOW"])
        bad_now = False
    except ValueError:  # registry.today() would fall back to the real clock and say nothing
        bad_now = True
    if cmd.get("sync_first"):  # the lane files as sync writes them now, so a case never holds a copy that goes stale
        subprocess.run([sys.executable, HARNESS_BIN, "registry", "sync", "--root", root], cwd=tmp, env=env, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    write_files(root, cmd.get("write") or {})  # type: ignore[arg-type]  # written here: a case keeps no .claude/ path
    modes = {os.path.join(root, *str(rel).split("/")): int(str(m), 8) for rel, m in (cmd.get("modes") or {}).items()}  # type: ignore[union-attr]
    before = snapshot_tree(root)  # before the modes: a case's file may be one that cannot be read
    for path, mode in modes.items():  # e.g. a folder sync may not write in, as a sandbox refuses one
        os.chmod(path, mode)
    try:
        p = subprocess.run([sys.executable, HARNESS_BIN, "registry"] + list(cmd["argv"]) + ["--root", root],  # type: ignore[arg-type]
                           cwd=tmp, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    finally:
        for path in modes:
            os.chmod(path, 0o755)  # so the case's folder can be removed
    lines = [s for s in (p.stdout + p.stderr).decode("utf-8", "replace").splitlines() if s.strip()]
    run = Run(r.verdict_of_code(p.returncode), lines, lines[-1] if lines else f"exit {p.returncode}")
    if bad_now:
        run.problems.append(f"cmd.json \"now\" {env['HARNESS_NOW']!r} is not an ISO time; the case ran on the real clock")
    if run.verdict != "PASS" and snapshot_tree(root) != before:
        run.problems.append(f"{run.verdict} but changed files under the project; nothing may be written")
    for rel, want in (expect.get("files") or {}).items():  # type: ignore[union-attr]
        path = os.path.join(root, *rel.split("/"))
        text = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if want is None and text is not None:
            run.problems.append(f"{rel} exists, expected it absent")
        elif want is not None and (text is None or want not in text):
            run.problems.append(f"{rel} {'is missing' if text is None else 'lacks ' + repr(want)}")
    return run


def run_config(case_dir: str, tmp: str, expect: Dict[str, object]) -> Run:
    under = ""
    if os.path.exists(os.path.join(case_dir, "cmd.json")):
        with open(os.path.join(case_dir, "cmd.json"), encoding="utf-8") as fh:
            under = str(json.load(fh).get("under", ""))  # a folder name above the project and the personal layer
    root = os.path.join(tmp, under, "project")
    os.makedirs(root)
    # symlinks=True: a case's link stays a link (a layer that is a link is refused, D105)
    if os.path.isdir(os.path.join(case_dir, "project")):
        shutil.copytree(os.path.join(case_dir, "project"), root, dirs_exist_ok=True, symlinks=True)
    env = {k: val for k, val in os.environ.items() if k != "HARNESS_POLICY_DIR"}
    env["HARNESS_CONFIG_HOME"] = personal_home(os.path.join(tmp, under))
    env["HARNESS_NOW"] = REGISTRY_NOW  # config check prints the registry's findings, price ages among them
    if os.path.isdir(os.path.join(case_dir, "personal")):
        shutil.copytree(os.path.join(case_dir, "personal"), env["HARNESS_CONFIG_HOME"], dirs_exist_ok=True, symlinks=True)
    if os.path.isdir(os.path.join(case_dir, "policy")):
        env["HARNESS_POLICY_DIR"] = os.path.join(tmp, "policy")
        shutil.copytree(os.path.join(PACKAGE_DIR, "policy"), env["HARNESS_POLICY_DIR"])
        for name in os.listdir(os.path.join(case_dir, "policy")):  # a case's link replaces the shipped file
            if os.path.islink(os.path.join(case_dir, "policy", name)):
                os.remove(os.path.join(env["HARNESS_POLICY_DIR"], name))
        shutil.copytree(os.path.join(case_dir, "policy"), env["HARNESS_POLICY_DIR"], dirs_exist_ok=True, symlinks=True)
    for rel in sorted(os.listdir(os.path.join(case_dir, "outside"))) if os.path.isdir(os.path.join(case_dir, "outside")) else []:
        src = os.path.join(case_dir, "outside", rel)  # what a case's link points at, beside the project
        (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, os.path.join(tmp, rel))
    cmd: Dict[str, object] = {"argv": ["check"]}
    if os.path.exists(os.path.join(case_dir, "cmd.json")):
        with open(os.path.join(case_dir, "cmd.json"), encoding="utf-8") as fh:
            cmd = json.load(fh)
    before = snapshot_tree(root)
    outs = []
    for extra in ([], ["--json"]):
        p = subprocess.run([sys.executable, HARNESS_BIN, "config"] + list(cmd["argv"]) + extra  # type: ignore[arg-type]
                           + ["--root", root], cwd=tmp, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        outs.append((p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")))
    (code, text), (jcode, jtext) = outs
    lines = [s for s in text.splitlines() if s.strip()]
    run = Run(r.verdict_of_code(code), lines, lines[-1] if lines else f"exit {code}")
    if jcode != code:
        run.problems.append(f"--json exited {jcode}, text exited {code}")
    if snapshot_tree(root) != before:
        run.problems.append("changed files under the project; config never writes")
    for word in expect.get("output_lacks") or []:  # type: ignore[union-attr]
        if str(word) in jtext:
            run.problems.append(f"the --json output holds {word!r}, which output_lacks names")
    if "content" in cmd["argv"]:  # type: ignore[operator]
        run.problems += leaked(case_terms(os.path.join(case_dir, "personal", "content.json"),
                                          os.path.join(case_dir, "project", ".harness", "content.json")), text, jtext)
    if expect.get("json"):
        try:
            data = json.loads(jtext.splitlines()[0])
        except (ValueError, IndexError):
            run.problems.append(f"--json printed no JSON object: {jtext[:120]}")
            return run
        for path, value in expect["json"]:  # type: ignore[union-attr]
            got = lookup(data, path)
            if got != value:
                run.problems.append(f"json {path}: {json.dumps(got)}, expected {json.dumps(value)}")
    return run


# The names a content layer's own keys have. As a key, one of these is the layer's shape and not private; as a
# value, the same word is whatever the person wrote there, and is.
CONTENT_KEYS = {"terms", "term", "word", "case_sensitive", "notes", "exclude"}


def leaked(terms: List[str], text: str, jtext: str) -> List[str]:
    """A problem for each private string that either output holds: as printed, and, for the JSON, as its
    strings read once it is parsed too (an escape such as `\\u00e9` must not hide a letter)."""
    def strings(node: object) -> Iterator[str]:
        if isinstance(node, str):
            yield node
        elif isinstance(node, list):
            for item in node:
                yield from strings(item)
        elif isinstance(node, dict):
            for key, value in node.items():
                yield str(key)
                yield from strings(value)

    read: List[str] = []
    for line in jtext.splitlines():
        try:
            read += list(strings(json.loads(line)))
        except ValueError:
            pass
    problems: List[str] = []
    for n, term in enumerate(terms, 1):
        for label, printed in (("text", text), ("--json", jtext), ("--json", "\n".join(read))):
            problem = f"the {label} output holds string {n} of the case's private ones"
            if (term.lower() in printed.lower() or term.upper() in printed.upper()) and problem not in problems:
                problems.append(problem)
    return problems


def case_terms(personal: str, project: str) -> List[str]:
    """What a content case must never print: every string in its personal layer, keys included (a list
    written in the wrong shape has terms for keys), apart from the layer's own key names where they are
    keys, and its `exclude`; and whatever a committed layer has under `terms`. A layer that is not JSON
    gives its quoted strings; one that cannot be read has none."""
    def strings(node: object, skip: Set[str]) -> Iterator[Tuple[str, bool]]:  # (the string, whether it is a key)
        if isinstance(node, str):
            yield node, False
        elif isinstance(node, list):
            for item in node:
                yield from strings(item, skip)
        elif isinstance(node, dict):
            for key, value in node.items():
                if key not in skip:
                    yield key, True
                    yield from strings(value, skip)

    out: List[str] = []
    for path, committed in ((personal, False), (project, True)):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                raw = fh.read()
        except OSError:
            continue
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            data = None
        if committed:
            found = list(strings(data.get("terms") if isinstance(data, dict) else None, set()))
        else:  # the quoted strings as written too: a key named twice, or a file that is not JSON
            quoted = []
            for m in re.finditer(r'"((?:[^"\\]|\\.)*)"(\s*:)?', raw):  # with its escapes read, where they can be
                try:
                    quoted.append((json.loads(f'"{m.group(1)}"'), bool(m.group(2))))
                except ValueError:
                    quoted.append((m.group(1), bool(m.group(2))))
            left_out = set(map(str, data.get("exclude") or [])) if isinstance(data, dict) and isinstance(data.get("exclude"), list) else set()
            found = list(strings(data, {"exclude"})) + [(s, key) for s, key in quoted if s not in left_out]
        for text, key in found:
            if key and text in CONTENT_KEYS:
                continue
            for part in re.split("[\ud800-\udfff]", text.strip()):  # around what no output can hold: the rest must not show
                if len(part) >= 3 and part not in out:
                    out.append(part)
    return out


def run_content(case_dir: str, tmp: str, expect: Dict[str, object]) -> Run:
    cmd: Dict[str, object] = {"argv": ["check"]}
    if os.path.exists(os.path.join(case_dir, "cmd.json")):
        with open(os.path.join(case_dir, "cmd.json"), encoding="utf-8") as fh:
            cmd = json.load(fh)
    tmp = os.path.realpath(tmp)
    base = os.path.join(tmp, str(cmd.get("under", "")))  # `under`: a folder name above the project and the personal layer
    root = os.path.join(base, "project")
    os.makedirs(root)
    if os.path.isdir(os.path.join(case_dir, "project")):
        shutil.copytree(os.path.join(case_dir, "project"), root, dirs_exist_ok=True, symlinks=True)
    env = {k: val for k, val in os.environ.items() if k != "HARNESS_POLICY_DIR"}
    env["HARNESS_CONFIG_HOME"] = personal_home(base)
    for key, value in (cmd.get("env") or {}).items():  # type: ignore[union-attr]
        env[str(key)] = str(value).replace("<tmp>", tmp)
    if os.path.isdir(os.path.join(case_dir, "personal")):
        shutil.copytree(os.path.join(case_dir, "personal"), env["HARNESS_CONFIG_HOME"], dirs_exist_ok=True, symlinks=True)
    if cmd.get("git"):
        who = dict(os.environ, **GIT_FIXED)
        if cmd.get("author_email"):
            who["GIT_AUTHOR_EMAIL"] = str(cmd["author_email"])
        if cmd.get("committer_email"):
            who["GIT_COMMITTER_EMAIL"] = str(cmd["committer_email"])

        def commit(message: str) -> None:
            for args in (["add", "-A"], ["commit", "-q", "--allow-empty", "-m", message]):
                subprocess.run(["git", *QUIET_GIT, "-C", root] + args, env=who, check=True, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "init", "-q", root], check=True, stdin=subprocess.DEVNULL)
        commit(str(cmd.get("message", "fixture")))
        second = cmd.get("second_commit")
        if isinstance(second, dict):
            for rel in second.get("remove") or []:
                os.remove(os.path.join(root, *str(rel).split("/")))
            write_files(root, second.get("write") or {})
            commit(str(second.get("message", "fixture, second")))
        if cmd.get("tag_message"):
            subprocess.run(["git", "-C", root, "tag", "-a", "v1", "-m", str(cmd["tag_message"])], env=who, check=True,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for step in cmd.get("steps") or []:  # type: ignore[union-attr]
            if "write" in step:
                write_files(root, step["write"])
            elif "remove" in step:  # if_there: a file one version of git writes and another does not
                for rel in step["remove"]:
                    if not step.get("if_there") or os.path.lexists(os.path.join(root, *str(rel).split("/"))):
                        os.remove(os.path.join(root, *str(rel).split("/")))
            elif "rmdir" in step:
                for rel in step["rmdir"]:
                    os.rmdir(os.path.join(root, *str(rel).split("/")))
            elif "commit" in step:
                commit(str(step["commit"]))
            elif "git" in step or "git_fails" in step:  # git_fails: a merge that stops on a conflict
                subprocess.run(["git", *QUIET_GIT, "-C", root] + [str(a) for a in step.get("git") or step["git_fails"]], env=who,
                               check="git" in step, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif "link" in step:  # {path: target}: what is at path, a folder too, gives way to a link
                for rel, target in step["link"].items():
                    at = os.path.join(root, *str(rel).split("/"))
                    if os.path.isdir(at) and not os.path.islink(at):
                        shutil.rmtree(at)
                    elif os.path.lexists(at):
                        os.remove(at)
                    os.symlink(str(target), at)
            elif "craft" in step:  # an object git reads and would not write: a header line added, or text put after one
                kind = str(step["craft"])
                raw = subprocess.run(["git", "-C", root, "cat-file", kind, str(step["of"])], check=True,
                                     stdout=subprocess.PIPE).stdout
                if "replace" in step:  # [old, new]: the first place the old text stands, in the bytes named
                    old, new = (str(s).encode(str(step.get("bytes", "utf-8"))) for s in step["replace"])
                    if old not in raw:
                        raise ValueError(f"cmd.json craft: nothing to replace in the {kind}")
                    raw = raw.replace(old, new, 1)
                head, gap, rest = raw.partition(b"\n\n")
                if "header" in step:
                    head += b"\n" + str(step["header"]).encode()
                elif "replace" in step:
                    pass
                else:
                    rows = head.split(b"\n")
                    at = [i for i, row in enumerate(rows) if row.startswith(str(step["after"]).encode() + b" ")][0]
                    rows[at] += str(step["text"]).encode()
                    head = b"\n".join(rows)
                made = subprocess.run(["git", "-C", root, "hash-object", "--literally", "-t", kind, "-w", "--stdin"],
                                      input=head + gap + rest, check=True, stdout=subprocess.PIPE).stdout.decode().strip()
                subprocess.run(["git", "-C", root, "update-ref", str(step["ref"]), made], check=True,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif "craft_tree" in step:  # a folder list git reads and would not write, in a commit of its own on HEAD
                spec = step["craft_tree"]
                listed = b""
                for mode, name, of in spec["entries"]:  # of: what the entry names, as `git rev-parse` takes it
                    sha = subprocess.run(["git", "-C", root, "rev-parse", "--verify", str(of)], check=True,
                                         stdout=subprocess.PIPE).stdout.decode().strip()
                    listed += f"{mode} {name}".encode() + b"\0" + bytes.fromhex(sha)
                made = subprocess.run(["git", "-C", root, "hash-object", "--literally", "-t", "tree", "-w", "--stdin"],
                                      input=listed, check=True, stdout=subprocess.PIPE).stdout.decode().strip()
                made = subprocess.run(["git", "-C", root, "commit-tree", made, "-p", "HEAD", "-m", str(spec.get("message", "crafted"))],
                                      env=who, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE).stdout.decode().strip()
                subprocess.run(["git", "-C", root, "update-ref", str(spec["ref"]), made], check=True,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif step.get("shallow"):  # as a clone of depth 1 is: HEAD's commit is the edge
                head = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], check=True, stdout=subprocess.PIPE).stdout
                with open(os.path.join(root, ".git", "shallow"), "wb") as fh:
                    fh.write(head)
            else:
                raise ValueError(f"cmd.json step not understood: {sorted(step)}")
    write_files(root, cmd.get("untracked") or {})  # type: ignore[arg-type]
    cwd = os.path.join(root, str(cmd.get("cwd", "")))
    before = snapshot_tree(root)
    outs = []
    for extra in ([], ["--json"]):
        p = subprocess.run([sys.executable, HARNESS_BIN, "content"] + [str(a) for a in cmd["argv"]] + extra  # type: ignore[union-attr]
                           + ["--root", root], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        outs.append((p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")))
    (code, text), (jcode, jtext) = outs
    lines = [s.replace(root, "<project>").replace(env["HARNESS_CONFIG_HOME"], "<personal>") for s in text.splitlines() if s.strip()]
    run = Run(r.verdict_of_code(code), lines, lines[-1] if lines else f"exit {code}")
    if jcode != code:
        run.problems.append(f"--json exited {jcode}, text exited {code}")
    if snapshot_tree(root) != before:
        run.problems.append("changed files under the project; content never writes")
    terms = case_terms(os.path.join(case_dir, "personal", "content.json"),
                       os.path.join(case_dir, "project", ".harness", "content.json"))
    terms += [str(w) for w in cmd.get("never_printed") or []]  # type: ignore[union-attr]
    run.problems += leaked(terms, text, jtext)  # the rule the gate exists for: where a term is, never what it is
    try:
        data = json.loads(jtext.splitlines()[0])
    except (ValueError, IndexError):
        run.problems.append(f"--json printed no JSON object: {jtext[:120]}")
        return run
    if data.get("result", "").replace(root, "<project>").replace(env["HARNESS_CONFIG_HOME"], "<personal>") != run.result:
        run.problems.append(f"--json result differs from the text result line: {data.get('result')}")
    if data.get("verdict") != run.verdict:
        run.problems.append(f"--json verdict {data.get('verdict')}, text {run.verdict}")
    for path, value in expect.get("json") or []:  # type: ignore[union-attr]
        got = lookup(data, path)
        if got != value:
            run.problems.append(f"json {path}: {json.dumps(got)}, expected {json.dumps(value)}")
    return run


def run_lint(case_dir: str, tmp: str, expect: Dict[str, object]) -> Run:
    root = os.path.join(tmp, "project")
    os.makedirs(root)
    if os.path.isdir(os.path.join(case_dir, "project")):
        shutil.copytree(os.path.join(case_dir, "project"), root, dirs_exist_ok=True)
    cmd: Dict[str, object] = {"argv": []}
    if os.path.exists(os.path.join(case_dir, "cmd.json")):
        with open(os.path.join(case_dir, "cmd.json"), encoding="utf-8") as fh:
            cmd = json.load(fh)
    for dirpath, _, names in os.walk(root):
        for name in names:
            path = os.path.join(dirpath, name)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            if "@@PROJECT@@" in text:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(text.replace("@@PROJECT@@", root))
    env = {k: val for k, val in os.environ.items() if k != "HARNESS_POLICY_DIR"}
    env["HARNESS_CONFIG_HOME"] = personal_home(tmp)
    env["HARNESS_NOW"] = REGISTRY_NOW  # lint loads the registry for its routing and lane checks
    if os.path.isdir(os.path.join(case_dir, "personal")):
        shutil.copytree(os.path.join(case_dir, "personal"), env["HARNESS_CONFIG_HOME"], dirs_exist_ok=True)
    if os.path.isdir(os.path.join(case_dir, "policy")):
        env["HARNESS_POLICY_DIR"] = os.path.join(tmp, "policy")
        shutil.copytree(os.path.join(PACKAGE_DIR, "policy"), env["HARNESS_POLICY_DIR"])
        shutil.copytree(os.path.join(case_dir, "policy"), env["HARNESS_POLICY_DIR"], dirs_exist_ok=True)
    argv = [str(a).replace("@@PROJECT@@", root) for a in cmd["argv"]]  # type: ignore[union-attr]
    for sub in cmd.get("git") or []:  # type: ignore[union-attr]
        subprocess.run(["git", "init", "-q", os.path.join(root, str(sub))], check=True, stdin=subprocess.DEVNULL)
    cwd = os.path.join(root, str(cmd.get("cwd", "")))
    before = snapshot_tree(root)
    outs = []
    for extra in ([], ["--json"]):
        p = subprocess.run([sys.executable, HARNESS_BIN, "lint"] + argv + extra + ["--root", root],
                           cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        outs.append((p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")))
    (code, text), (jcode, jtext) = outs
    lines = [s.replace(root, "<project>") for s in text.splitlines() if s.strip()]
    run = Run(r.verdict_of_code(code), lines, lines[-1] if lines else f"exit {code}")
    if jcode != code:
        run.problems.append(f"--json exited {jcode}, text exited {code}")
    if snapshot_tree(root) != before:
        run.problems.append("changed files under the project; lint never writes")
    try:
        data = json.loads(jtext.splitlines()[0])
    except (ValueError, IndexError):
        run.problems.append(f"--json printed no JSON object: {jtext[:120]}")
        return run
    if data.get("result", "").replace(root, "<project>") != run.result:
        run.problems.append(f"--json result differs from the text result line: {data.get('result')}")
    for path, value in expect.get("json") or []:  # type: ignore[union-attr]
        got = lookup(data, path)
        if got != value:
            run.problems.append(f"json {path}: {json.dumps(got)}, expected {json.dumps(value)}")
    return run


# A commit may start git's own upkeep and leave it running, in the folder a control compares before and after.
QUIET_GIT = ("-c", "maintenance.auto=false")
GIT_FIXED = {"GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "fixture@invalid", "GIT_COMMITTER_NAME": "fixture",
             "GIT_COMMITTER_EMAIL": "fixture@invalid", "GIT_AUTHOR_DATE": "2026-01-01T00:00:00+0000",
             "GIT_COMMITTER_DATE": "2026-01-01T00:00:00+0000"}


def snapshot_tree(root: str) -> Dict[str, bytes]:
    out = {}
    for dirpath, _, names in os.walk(root):
        for name in names:
            path = os.path.join(dirpath, name)
            if os.path.islink(path):  # a case's link, which may point nowhere: compared as a link
                out[os.path.relpath(path, root)] = b"link -> " + os.readlink(path).encode()
                continue
            with open(path, "rb") as fh:
                out[os.path.relpath(path, root)] = fh.read()
    return out


EXPECT_KEYS = {  # what each group's runner reads from expect.json; run_case reads the "*" keys
    "*": {"verdict", "reason_contains", "output_contains", "output_lacks"},
    "validate": set(), "log": {"file", "record", "record_lacks", "requests", "keychain_argv"}, "scoreboard": {"json"}, "registry": {"files"}, "config": {"json"}, "content": {"json"}, "lint": {"json"},
    "module": set(),
    "hook": {"exit", "context_contains", "mac_contains", "no_mac", "no_notes", "notes_contains"},
    "gate": {"timeout_s", "max_duration_s", "detail_lines", "pids_file", "spec_at", "environ"},
}


def run_case(gate: str, case: str, case_dir: str, timings: List[int]) -> Tuple[bool, str, bool]:
    """Returns (ok, message, adapter compared)."""
    with open(os.path.join(case_dir, "expect.json"), encoding="utf-8") as fh:
        expect = json.load(fh)
    unchecked = sorted(set(expect) - EXPECT_KEYS["*"] - EXPECT_KEYS.get(gate.split("-")[0] if gate.startswith(("validate-", "hook-")) else gate,
                                                                         EXPECT_KEYS["gate"]))
    if unchecked:  # an expectation nothing reads would pass silently
        return False, f"expect.json key(s) {', '.join(unchecked)} are not checked for {gate} cases", False
    if expected_from_name(case) != expect.get("verdict"):
        return False, f"case name says {expected_from_name(case)}, expect.json says {expect.get('verdict')}", False
    tmp = tempfile.mkdtemp(prefix="harness-selftest-")
    try:
        if gate.startswith("validate-"):
            run = run_validate(gate, case_dir, tmp, timings)
        elif gate == "log":
            run = run_log(case_dir, tmp, expect)
        elif gate == "scoreboard":
            run = run_scoreboard(case_dir, tmp, expect)
        elif gate == "registry":
            run = run_registry(case_dir, tmp, expect)
        elif gate == "config":
            run = run_config(case_dir, tmp, expect)
        elif gate == "lint":
            run = run_lint(case_dir, tmp, expect)
        elif gate == "content":
            run = run_content(case_dir, tmp, expect)
        elif gate == "module":
            run = run_module(case_dir, tmp)
        elif gate.startswith("hook-"):
            run = run_hook(gate, case_dir, tmp, expect, timings)
        elif os.path.exists(os.path.join(case_dir, "gate")) or os.path.exists(os.path.join(case_dir, "spec.md")):
            run = run_gate(case_dir, tmp, expect)
        else:
            return False, "no gate file or spec.md, and the group is not validate-* or hook-*", False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if run.verdict != expect["verdict"]:
        first = f" | first: {run.lines[0]}" if run.lines else ""
        return False, f"expected {expect['verdict']}, got {run.verdict}: {run.result}{first}", False
    want = expect.get("reason_contains")
    if want and not any(want in line for line in run.lines + [run.result]):
        return False, f"{run.verdict} but not for the expected reason '{want}'; got: {(run.lines or [run.result])[0]}", False
    for want in expect.get("output_contains", []):
        if not any(str(want) in line for line in run.lines + [run.result]):
            run.problems.append(f"output lacks '{want}'")
    for unwanted in expect.get("output_lacks", []):
        if any(str(unwanted) in line for line in run.lines + [run.result]):
            run.problems.append(f"output has '{unwanted}'")
    disagree = [f"{m} adapter gave {got}" for m, got in run.adapter.items() if got != run.verdict]
    if disagree or run.problems:
        return False, "; ".join(disagree + run.problems), False
    note = f" [adapter skipped: {run.adapter_skipped}]" if run.adapter_skipped else ""
    note += "".join(f" [{n}]" for n in run.notes)
    return True, run.result + note, bool(run.adapter)


def main(argv: List[str]) -> int:
    """Every control runs with an empty personal layer unless the case brings its own."""
    saved = {k: os.environ.get(k) for k in ("HARNESS_CONFIG_HOME", "HARNESS_POLICY_DIR", "GIT_CEILING_DIRECTORIES", "TMPDIR") + GIT_DROPPED}
    saved_tempdir = tempfile.tempdir
    if threading.current_thread() is threading.main_thread():  # `timeout` and a cancelled CI run send it: the folders go then too
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    # Every temporary folder of the run, those of its child processes too, lies in this one: a child that is
    # killed when the run is stopped cannot remove its own.
    scratch = tempfile.mkdtemp(prefix="harness-selftest-")
    # A control's repository is the one in its own folder. In a hook git names the caller's instead, and a
    # temporary folder kept inside somebody's repository would be taken for a part of that.
    try:
        for k in GIT_DROPPED:
            os.environ.pop(k, None)
        os.environ["TMPDIR"] = tempfile.tempdir = scratch
        os.environ["GIT_CEILING_DIRECTORIES"] = os.pathsep.join(dict.fromkeys([scratch, os.path.realpath(scratch)]))
        os.environ["HARNESS_CONFIG_HOME"] = os.path.join(scratch, "home")
        os.mkdir(os.environ["HARNESS_CONFIG_HOME"])
        os.environ.pop("HARNESS_POLICY_DIR", None)
        return run_all(argv)
    finally:
        tempfile.tempdir = saved_tempdir
        shutil.rmtree(scratch, ignore_errors=True)
        for k, val in saved.items():
            if val is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = val


def loopback_blocked() -> Optional[str]:
    """Why a local port cannot be opened here, or None. The log controls need one (KeyServer)."""
    import socket

    try:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
    except OSError as exc:
        return exc.strerror or str(exc)
    return None


@contextlib.contextmanager
def controls_here() -> Iterator[Optional[str]]:
    """Point FIXTURES_DIR and HARNESS_BIN at this copy's controls and launcher; yields why it cannot, or None.

    A checkout has both as files. An installed copy has the controls as an archive inside the package
    (controls.py): they are unpacked, every byte checked, into a private temporary folder with a launcher
    for this copy beside them, and the folder is removed afterwards.
    """
    global FIXTURES_DIR, HARNESS_BIN, CONTROLS_FROM
    if os.path.isdir(FIXTURES_DIR) and os.path.isfile(HARNESS_BIN):
        yield None  # a checkout, or already unpacked by a caller further out
        return
    archive = os.path.join(PACKAGE_DIR, controls.ARCHIVE_NAME)
    if not os.path.isfile(archive):
        yield (f"this copy has no controls: no fixtures/ folder beside harnesslib/ and no {controls.ARCHIVE_NAME} "
               "inside it; install it from the repository, or run `bin/harness selftest` in a clone")
        return
    saved = FIXTURES_DIR, HARNESS_BIN, CONTROLS_FROM
    tmp = tempfile.mkdtemp(prefix="harness-selftest-controls-")
    try:
        try:
            controls.unpack(archive, os.path.join(tmp, "fixtures"))
        except controls.Refused as exc:
            yield f"the controls archive in this copy is refused: {exc}"
            return
        os.makedirs(os.path.join(tmp, "bin"))
        with open(os.path.join(tmp, "bin", "harness"), "w", encoding="utf-8") as fh:
            fh.write(LAUNCHER.format(import_dir=HARNESS_DIR))
        FIXTURES_DIR, HARNESS_BIN = os.path.join(tmp, "fixtures"), os.path.join(tmp, "bin", "harness")
        CONTROLS_FROM = "the package's archive"
        yield None
    finally:
        FIXTURES_DIR, HARNESS_BIN, CONTROLS_FROM = saved
        shutil.rmtree(tmp, ignore_errors=True)


def run_all(argv: List[str]) -> int:
    with controls_here() as problem:
        if problem:
            print(f"ERROR selftest: {problem}"[:300], file=sys.stderr)
            return r.ERROR
        return run_controls(argv)


def run_controls(argv: List[str]) -> int:
    only = argv[0] if argv else None
    groups = sorted(g for g in os.listdir(FIXTURES_DIR) if not g.startswith(".") and os.path.isdir(os.path.join(FIXTURES_DIR, g)))
    if only is not None and only not in groups:  # a group that is gone must not pass on no controls
        print(f"ERROR selftest: no group named '{only[:40]}' in {CONTROLS_FROM}; known: {', '.join(groups)}"[:300], file=sys.stderr)
        return r.ERROR
    n_git = int(os.environ.get("GIT_CONFIG_COUNT") or 0) if (os.environ.get("GIT_CONFIG_COUNT") or "0").isdigit() else 0
    # Fixture repositories are made with the person's git. Their signing must not reach them, nor git's own
    # upkeep, which runs on after a commit and can change a repository while a control watches it.
    for key, value in (("commit.gpgsign", "false"), ("tag.gpgsign", "false"), ("maintenance.auto", "false"), ("gc.auto", "0")):
        os.environ[f"GIT_CONFIG_KEY_{n_git}"], os.environ[f"GIT_CONFIG_VALUE_{n_git}"] = key, value
        n_git += 1
    os.environ["GIT_CONFIG_COUNT"] = str(n_git)
    if only in (None, "log"):
        blocked = loopback_blocked()
        if blocked:  # the selftest cannot judge, so ERROR (D15), not a traceback halfway through
            print(f"ERROR selftest: cannot open a local port on 127.0.0.1 ({blocked}), which the log "
                  f"controls (from {CONTROLS_FROM}) need; in Claude Code's sandbox set "
                  "sandbox.network.allowLocalBinding: true, or run the selftest outside it"[:300], file=sys.stderr)
            return r.ERROR
    failures: List[str] = []
    timings: List[int] = []
    n = compared = 0
    for gate in sorted(os.listdir(FIXTURES_DIR)):
        gate_dir = os.path.join(FIXTURES_DIR, gate)
        if gate.startswith(".") or not os.path.isdir(gate_dir) or (only and gate != only):
            continue  # a dot folder is a tool's, not a group (Claude Code leaves .claude/ in a shell's cwd)
        cases = sorted(c for c in os.listdir(gate_dir)
                       if not c.startswith(".") and os.path.isdir(os.path.join(gate_dir, c)))
        if "positive" not in cases or not any(c.startswith("negative-") for c in cases):
            failures.append(f"{gate}: needs a positive/ and at least one negative-<reason>/ control")
        for case in cases:
            n += 1
            ok, why, adapted = run_case(gate, case, os.path.join(gate_dir, case), timings)
            compared += adapted
            print(f"{'ok  ' if ok else 'BAD '} {gate}/{case}: {why}")
            if not ok:
                failures.append(f"{gate}/{case}")
    if not n and not failures:
        print(f"ERROR selftest: no control was run from {CONTROLS_FROM}, so nothing was judged", file=sys.stderr)
        return r.ERROR
    if failures:
        print(f"FAIL selftest: {len(failures)} of {n} control(s) wrong, controls from {CONTROLS_FROM}: {', '.join(failures)}"[:300], file=sys.stderr)
        return r.FAIL
    slowest = f", slowest hook process {max(timings)} ms" if timings else ""
    print(f"PASS selftest: {n} control(s), each with its verdict and exact reason; "
          f"hook adapter agreed with the CLI on {compared}{slowest}; controls from {CONTROLS_FROM}")
    return r.PASS
