"""`harness lint [<spec.md|dir>...] [--parallel] [--agents] [--root DIR] [--json]`: check task specs before anything runs (B3).

A task spec is the work order (docs/CONTRACTS.md §1): a `harness-spec` JSON header plus
prose sections. Lint checks each spec on its own, then the specs given together as a batch, and
(with --agents, or with no paths) the generated lane files. With no paths it lints every spec in
the project's task folder (`tasks_dir`, files matching `spec_file_pattern`) and the lane files.

Per spec, errors: no-header, bad-header, bad-version, missing-field, bad-id, id-filename,
bad-family, bad-task-type, bad-status, bad-assignee, bad-branch, bad-owns, bad-forbids,
owns-forbids-overlap, owns-spec (D54: no task owns its spec, another spec, or anything under
tasks_dir), bad-read-first, missing-read-first, bad-gate, gate-missing, gate-not-executable (a
repo-relative gate.argv[0] resolves against the checkout holding the spec, as `harness gate`
does; D53), gate-owned (a worker that can edit its gate has no gate), bad-exit-map (D43), bad-gate-env (F01),
bad-review-tier, bad-parallel-safe, bad-budget, bad-checkpoint, bad-routing, unknown-lane,
alias-model (a scripted lane whose resolved model is an alias or unset), missing-section, section-order, owns-not-in-prose, prose-not-in-owns,
read-first-not-in-prose, status-mismatch, branch-mismatch (D16: the JSON and the prose agree),
done-when-no-command, unknown-field (a misspelled field drops its rule silently; D70).
Warnings: pointer-phrase, build-no-file.
Batch: duplicate-id; shared-owner (a path owned by two open specs: an error with --parallel,
else a warning that they must run one after the other); not-parallel-safe (--parallel only).
Lane files: agent-no-model, agent-alias-model, agent-unknown-model, agent-no-effort,
agent-bad-effort (the registry follow-ups from D41).

Rules ported from muster's manifest lint (muster/muster/manifest.py, the author's own, 2026-09-02;
D8): an alias or unset model is an error, not a default; a path owned by two tasks; a check
that is missing or not absolute; a path both owned and forbidden; a task that owns nothing.

Settings are the `lint` config name, three layers (harnesslib/policy/lint.json; `harness config
show lint`): mode (enforce, or advisory: findings print, nothing FAILs; B3's demotion, D59),
tasks_dir, spec_file_pattern, required_sections (in order), brief_ends_at (pointer phrases are
looked for in the sections before it), pointer_phrases, done_when_exempt (Done-when bullets that
are a person's check, not a command), agents_glob, and checks {<id>: error|warning|off}. A personal
layer may only tighten: raise mode or a check's severity, or add pointer phrases.

Exit 0 PASS (no errors), 1 FAIL, 3 ERROR (a named file cannot be read, a config or registry
layer cannot be read). Result line `PASS|FAIL|ERROR lint: ...`.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import sys
from typing import Any, Dict, Iterator, List, Optional, Tuple

from harnesslib import config
from harnesslib import result as r
from harnesslib import spec as spec_mod
from harnesslib.config import Finding

MODES = ("advisory", "enforce")
SEVERITIES = ("off", "warning", "error")
FAMILIES = ("code", "research", "analysis", "planning", "spec", "review")
STATUSES = ("open", "in progress", "in review", "merged", "closed")
OPEN_STATUSES = ("open", "in progress", "in review")
FINISHED_STATUSES = ("merged", "closed")
AGENTS = ("claude-code", "codex", "antigravity-cli", "gemini-cli", "script", "human")
TIERS = ("P0", "P1", "P2", "P3")
MAX_ATTEMPTS = 8
ID_RE = re.compile(r"^[0-9]{3}-[a-z0-9]+(-[a-z0-9]+)*$")
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
REQUIRED = ("spec_version", "id", "family", "task_type", "status", "owns", "gate", "review_tier")
KNOWN = set(REQUIRED) | {"assignee", "branch", "forbids", "read_first", "parallel_safe", "budget",
                         "checkpoint_every_n_tool_calls", "routing"}
WARNINGS = {"pointer-phrase", "build-no-file"}
BACKTICK = re.compile(r"`([^`]+)`")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
PATHISH = re.compile(r"/|\.[A-Za-z][A-Za-z0-9]{0,7}$")
BARE_PATH = re.compile(r"(?<![\w`])[\w.-]+/[\w./-]*[\w/]")
CONFIG_OPT_IN = False  # lint runs wherever it is asked to; a personal layer can only tighten it


# ---- the `lint` config name (owner, for harness config) -------------------------------

def config_check(cfg: Dict[str, Any]) -> List[Finding]:
    out: List[Finding] = []
    if cfg.get("mode") not in MODES:
        out.append(Finding("bad-mode", "mode", f"{json.dumps(cfg.get('mode'))} is not one of {', '.join(MODES)}"))
    for key in ("tasks_dir", "brief_ends_at", "agents_glob", "spec_file_pattern"):
        if not isinstance(cfg.get(key), str) or not cfg.get(key):
            out.append(Finding("bad-shape", key, "must be a non-empty string"))
    if isinstance(cfg.get("spec_file_pattern"), str):
        try:
            re.compile(cfg["spec_file_pattern"])
        except re.error as exc:
            out.append(Finding("bad-shape", "spec_file_pattern", f"is not a regular expression: {exc}"))
    for key in ("required_sections", "pointer_phrases", "done_when_exempt"):
        val = cfg.get(key)
        if not isinstance(val, list) or not all(isinstance(s, str) and s for s in val):
            out.append(Finding("bad-shape", key, "must be a list of non-empty strings"))
    if isinstance(cfg.get("required_sections"), list) and cfg.get("brief_ends_at") not in cfg["required_sections"]:
        out.append(Finding("bad-shape", "brief_ends_at", "must be one of required_sections"))
    checks = cfg.get("checks", {})
    if not isinstance(checks, dict):
        out.append(Finding("bad-shape", "checks", "must be an object of check id to error, warning or off"))
    else:
        for cid, sev in sorted(checks.items()):
            if sev not in SEVERITIES:
                out.append(Finding("bad-severity", f"checks.{cid}", f"{json.dumps(sev)} is not one of {', '.join(SEVERITIES)}"))
    return out


def severity_of(cfg: Dict[str, Any], cid: str) -> str:
    checks = cfg.get("checks") if isinstance(cfg.get("checks"), dict) else {}
    sev = checks.get(cid)
    return sev if sev in SEVERITIES else ("warning" if cid in WARNINGS else "error")


def config_personal_check(committed: Dict[str, Any], personal: Dict[str, Any],
                          merged: Dict[str, Any]) -> List[Finding]:
    """A personal layer may only tighten: raise mode or a check's severity, or add pointer phrases."""
    out: List[Finding] = []
    for path, _ in config.leaves(personal):
        where = config.dotted(path)
        if path == ("notes",):
            continue
        if path == ("mode",):
            if merged.get("mode") in MODES and committed.get("mode") in MODES \
                    and MODES.index(merged["mode"]) < MODES.index(committed["mode"]):
                out.append(Finding("personal-loosens", where, f"a personal layer may not lower mode "
                                   f"({committed['mode']} -> {merged['mode']}); that is a project change, made in a commit"))
            continue
        if len(path) == 2 and path[0] == "checks":
            old, new = severity_of(committed, path[1]), severity_of(merged, path[1])
            if new in SEVERITIES and SEVERITIES.index(new) < SEVERITIES.index(old):
                out.append(Finding("personal-loosens", where, f"a personal layer may not lower a check "
                                   f"({old} -> {new}); that is a project change, made in a commit"))
            continue
        if path == ("pointer_phrases",):
            if not set(committed.get("pointer_phrases") or []) <= set(merged.get("pointer_phrases") or []):
                out.append(Finding("personal-loosens", where, "a personal layer may add pointer phrases, not drop them"))
            continue
        out.append(Finding("personal-not-allowed", where, "a personal layer may only raise mode or a check's "
                           f"severity, or add pointer phrases; {where} is a project change, made in a commit"))
    return out


# ---- reading a spec -----------------------------------------------------------------

class Spec:
    def __init__(self, path: str, rel: str):
        self.path, self.rel = path, rel
        self.text = ""
        self.header: Optional[Dict[str, Any]] = None
        self.sections: List[Tuple[str, List[str]]] = []  # (title, body lines), in file order
        self.preamble: List[str] = []                     # lines before the first section

    def section(self, title: str) -> Optional[List[str]]:
        return next((body for t, body in self.sections if t == title), None)


def fence_step(fence: Optional[Tuple[str, int]], line: str) -> Optional[Tuple[str, int]]:
    """The code fence open after this line, as (character, length), or None.

    A fence opens with three or more backticks or tildes and closes with a line of the same
    character, at least as many of them and nothing after: a shorter run, the other character or
    a line with words after the run is the block's text. A backtick run with a backtick later on
    the line opens nothing (it is a code span)."""
    m = FENCE.match(line)
    if not m:
        return fence
    run, rest = m.group(1), m.group(2)
    if fence is None:
        return None if run[0] == "`" and "`" in rest else (run[0], len(run))
    return None if run[0] == fence[0] and len(run) >= fence[1] and not rest.strip() else fence


def parse_prose(spec: Spec) -> None:
    fence: Optional[Tuple[str, int]] = None
    current: Optional[List[str]] = None
    for line in spec.text.splitlines():
        fence = fence_step(fence, line)
        if fence is None and line.startswith("## "):  # a fence's own lines never start with ##
            current = []
            spec.sections.append((line[3:].strip(), current))
            continue
        (spec.preamble if current is None else current).append(line)


def covers(entry: str, path: str) -> bool:
    return entry == path or (entry.endswith("/") and path.startswith(entry))


def reaches(entry: str, folder: str) -> bool:
    """An owns entry could cover something in folder (ending in /): it lies inside it, is the
    folder itself (with or without the slash), or is a directory that contains it."""
    return (entry.rstrip("/") + "/").startswith(folder) or (entry.endswith("/") and folder.startswith(entry))


def rel_to(root: str, path: str) -> Optional[str]:
    real_root, real = os.path.realpath(root), os.path.realpath(path)
    return os.path.relpath(real, real_root).replace(os.sep, "/") if real.startswith(real_root + os.sep) else None


def bullets(body: List[str]) -> List[str]:
    """Top-level `- ` bullets, each with its continuation lines."""
    out: List[str] = []
    for line in body:
        if line.startswith("- "):
            out.append(line[2:])
        elif out and line.startswith(" ") and line.strip():
            out[-1] += " " + line.strip()
        elif not line.strip() and out:
            out.append("")
    return [b for b in out if b]


def numbered(body: List[str]) -> List[str]:
    out: List[str] = []
    for line in body:
        if re.match(r"^\d+\.\s", line):
            out.append(line)
        elif out and line.strip():
            out[-1] += " " + line.strip()
    return out


def unreadable(line: str) -> bool:
    """Lint cannot say which code spans a reader sees on this line: it has an escaped backtick,
    two backticks together, or an odd number of them. A code fence's own line is not such a line."""
    if FENCE.match(line):
        return False
    return "\\`" in line or "``" in line or line.count("`") % 2 == 1


def code_spans(lines: List[str]) -> List[str]:
    """Every code span that opens and closes on one line, the spaces just inside it dropped.
    A line lint cannot read names nothing."""
    return [m.strip(" ") for line in lines if not unreadable(line) for m in BACKTICK.findall(line)]


def shown_lines(section: List[str]) -> List[str]:
    """The lines of a section that no HTML comment touches.

    Lint fails closed on what a reader can see, so this hides too much sooner than too little: a
    comment runs from <!-- to the next --> or to the end of the section, whatever stands around
    the markers, and a --> with no comment open hides every line up to it (the comment began
    above the section)."""
    hidden = [False] * len(section)
    inside = False
    for n, line in enumerate(section):
        at = 0
        while True:
            if inside:
                hidden[n] = True
                end = line.find("-->", at)
                if end == -1:
                    break
                inside, at = False, end + 3
                continue
            start, end = line.find("<!--", at), line.find("-->", at)
            if end != -1 and (start == -1 or end < start):
                hidden[:n + 1] = [True] * (n + 1)
                at = end + 3
            elif start != -1:
                hidden[n] = True
                inside, at = True, start + 4
            else:
                break
    return [line for line, gone in zip(section, hidden) if not gone]


def good_read_first(entry: Any) -> bool:
    return isinstance(entry, str) and bool(entry) and entry.isprintable()


def names_a_file(text: str) -> bool:
    if any(PATHISH.search(span.split()[0] if span.split() else span) or "/" in span for span in BACKTICK.findall(text)):
        return True
    return bool(BARE_PATH.search(BACKTICK.sub("", text)))


def prose_fields(preamble: List[str], label: str) -> Iterator[str]:
    """What each bold declaration of label before the first section says.

    Lint fails closed here. The label counts wherever it stands in bold, the fenced header
    included, in any letter case, with ** or __, the colon inside the bold or after it, escaped
    or not. The value
    runs to the next ' · ', the next declaration of the same label or the end of the line; one
    whole pair of backticks around it is dropped. An empty value, or one with a backtick left
    over, is a value like any other, so it cannot agree with the header."""
    bold = r"(?:\*\*|__)"
    declared = re.compile(rf"{bold}\s*{re.escape(label)}\s*(?:\\?:\s*{bold}|{bold}\s*\\?:)", re.I)
    for line in preamble:
        for field in declared.split(line)[1:]:
            value = re.split(r"\s+·\s+", field, maxsplit=1)[0].strip()
            if len(value) >= 2 and value[0] == value[-1] == "`" and "`" not in value[1:-1]:
                value = value[1:-1].strip()
            yield value


# ---- per-spec checks ----------------------------------------------------------------

class Linter:
    def __init__(self, root: str, cfg: Dict[str, Any], registry: Optional[Any] = None):
        self.root, self.cfg = root, cfg
        self.findings: List[Finding] = []
        self._registry = registry
        self._registry_loaded = registry is not None

    def add(self, cid: str, where: str, message: str) -> None:
        sev = severity_of(self.cfg, cid)
        if sev != "off":
            self.findings.append(Finding(cid, where, message, sev))

    def registry(self) -> Dict[str, Any]:
        """The registry in effect; read only when a spec routes or lane files are checked."""
        if not self._registry_loaded:
            from harnesslib import registry as reg_mod

            try:
                self._registry = reg_mod.load(self.root)[0]
            except (config.LoadError, reg_mod.LoadError) as exc:
                raise LintError(f"cannot read the registry: {exc}")
            self._registry_loaded = True
        return self._registry or {}

    def read(self, path: str) -> Spec:
        rel = rel_to(self.root, path) or path
        spec = Spec(path, rel)
        try:
            with open(path, encoding="utf-8") as fh:
                spec.text = fh.read()
        except (OSError, UnicodeDecodeError) as exc:
            raise LintError(f"cannot read spec {path}: {getattr(exc, 'strerror', None) or exc}")
        parse_prose(spec)
        try:
            spec.header = spec_mod.read_header(path)
        except spec_mod.SpecError as exc:
            cid = "no-header" if "has no harness-spec block" in str(exc) else "bad-header"
            self.add(cid, spec.rel, str(exc).replace(path, spec.rel))
        return spec

    def check(self, spec: Spec) -> None:
        if spec.header is not None:
            self.check_header(spec, spec.header)
        self.check_prose(spec)

    def check_header(self, spec: Spec, h: Dict[str, Any]) -> None:
        w = spec.rel
        for key in REQUIRED:
            if key not in h:
                self.add("missing-field", w, f"harness-spec has no '{key}' (required, CONTRACTS.md §1.1)")
        for key in sorted(set(h) - KNOWN):
            self.add("unknown-field", w, f"'{key}' is not a spec field (CONTRACTS.md §1.1); a typo is silently ignored")
        if "spec_version" in h and h["spec_version"] != 1:
            self.add("bad-version", w, f"spec_version {json.dumps(h['spec_version'])}; this lint reads version 1")
        tid = h.get("id")
        if "id" in h:
            if not isinstance(tid, str) or not ID_RE.match(tid):
                self.add("bad-id", w, f"id {json.dumps(tid)} is not NNN-slug")
            elif tid != os.path.basename(spec.path)[:-3]:
                self.add("id-filename", w, f"id '{tid}' differs from the file name '{os.path.basename(spec.path)}'")
        self.enum(h, "family", FAMILIES, "bad-family", w)
        if "task_type" in h and not (isinstance(h["task_type"], str) and SLUG_RE.match(h["task_type"])):
            self.add("bad-task-type", w, f"task_type {json.dumps(h['task_type'])} is not a lowercase slug")
        self.enum(h, "status", STATUSES, "bad-status", w)
        self.enum(h, "review_tier", TIERS, "bad-review-tier", w)
        self.check_assignee(h.get("assignee"), w)
        if "branch" in h and not (isinstance(h["branch"], str) and h["branch"]):
            self.add("bad-branch", w, "branch must be a non-empty string")
        owns = self.path_list(h, "owns", "bad-owns", w, required=True)
        forbids = self.path_list(h, "forbids", "bad-forbids", w, required=False)
        for f in forbids:
            for o in owns:
                if covers(f, o):
                    self.add("owns-forbids-overlap", w, f"'{o}' is both owned and forbidden ('{f}')")
        tasks = self.cfg["tasks_dir"].strip("/") + "/"
        for o in owns:
            if spec.rel and not os.path.isabs(spec.rel):
                if covers(o, spec.rel):
                    self.add("owns-spec", w, f"owns '{o}' covers the spec itself; a worker that can edit its "
                             "spec can swap its gate or widen owns (D54)")
                    continue
            if reaches(o, tasks):
                self.add("owns-spec", w, f"owns '{o}' could cover a spec: specs live in {tasks}, and a worker "
                         "that can edit a spec can swap its gate or widen owns (D54)")
        self.check_read_first(h, w)
        self.check_gate(h.get("gate"), owns, w, spec.path)
        if "parallel_safe" in h and not isinstance(h["parallel_safe"], bool):
            self.add("bad-parallel-safe", w, "parallel_safe must be true or false")
        self.check_budget(h.get("budget"), w)
        n = h.get("checkpoint_every_n_tool_calls")
        if n is not None and (isinstance(n, bool) or not isinstance(n, int) or n < 1):
            self.add("bad-checkpoint", w, "checkpoint_every_n_tool_calls must be a whole number above 0, or null")
        if "routing" in h:
            self.check_routing(h["routing"], w)

    def enum(self, h: Dict[str, Any], key: str, allowed: Tuple[str, ...], cid: str, w: str) -> None:
        if key in h and h[key] not in allowed:
            self.add(cid, w, f"{key} {json.dumps(h[key])} is not one of {', '.join(allowed)}")

    def check_assignee(self, a: Any, w: str) -> None:
        if a is None:
            return
        if not isinstance(a, dict) or not isinstance(a.get("person"), str) or not a.get("person"):
            self.add("bad-assignee", w, "assignee must be null or {person, agent, model}")
            return
        if a.get("agent") not in AGENTS:
            self.add("bad-assignee", w, f"assignee.agent {json.dumps(a.get('agent'))} is not one of {', '.join(AGENTS)}")
        if a.get("model") is not None and not (isinstance(a["model"], str) and a["model"]):
            self.add("bad-assignee", w, "assignee.model must be the model as reported, or null")

    def path_list(self, h: Dict[str, Any], key: str, cid: str, w: str, required: bool) -> List[str]:
        if key not in h:
            return []  # for a required key, missing-field already said so
        val = h[key]
        if not isinstance(val, list) or not all(isinstance(p, str) and p for p in val):
            self.add(cid, w, f"{key} must be a list of paths")
            return []
        if required and not val:
            self.add(cid, w, f"{key} is empty: the gate cannot check ownership, and overlap with other "
                     "tasks cannot be audited")
        good = []
        for p in val:
            if p.startswith("/") or "\\" in p or ".." in p.split("/") or p.startswith("./"):
                self.add(cid, w, f"{key} entry '{p}' must be a repo-relative path with /, no '..' or './'")
            else:
                good.append(p)
        return good

    def check_read_first(self, h: Dict[str, Any], w: str) -> None:
        val = h.get("read_first", [])
        if not isinstance(val, list):
            self.add("bad-read-first", w, "read_first must be a list of paths")
            return
        good: List[str] = []
        for p in val:
            if not isinstance(p, str) or not p:
                self.add("bad-read-first", w, f"read_first must be a list of paths; got entry {p!r}")
            elif not p.isprintable():
                self.add("bad-read-first", w, f"read_first entry {p!r} contains a control or other unprintable character")
            else:
                good.append(p)
        if h.get("status") in FINISHED_STATUSES:
            return  # read already; the work may have removed or moved it since (D134)
        for p in good:
            full = p if os.path.isabs(p) else os.path.join(self.root, *p.split("/"))
            if not os.path.exists(full):
                self.add("missing-read-first", w, f"read_first '{p}' does not exist under {self.root}")

    def check_gate(self, gate: Any, owns: List[str], w: str, spec_path: str) -> None:
        if gate is None:
            return  # missing-field
        if not isinstance(gate, dict):
            self.add("bad-gate", w, "gate must be an object with argv and timeout_s")
            return
        argv = gate.get("argv")
        if not isinstance(argv, list) or not argv or not all(isinstance(a, str) and a for a in argv):
            self.add("bad-gate", w, "gate.argv must be a non-empty list of strings (exit 0 is the only pass)")
        else:
            # D53: a repo-relative argv[0] resolves against the checkout holding the spec (the
            # lint root when the spec is in no git checkout), never a worktree, as `harness gate` does
            given = argv[0]
            exe = spec_mod.resolve_gate(given, None if os.path.isabs(given)
                                        else spec_mod.checkout_of(spec_path) or self.root) or given
            shown = exe if exe == given else f"{given} (resolved to {exe})"
            if not os.path.isfile(exe):
                self.add("gate-missing", w, f"gate.argv[0] {shown} does not exist")
            elif not os.access(exe, os.X_OK):
                self.add("gate-not-executable", w, f"gate.argv[0] {shown} is not executable")
            else:
                rel = rel_to(self.root, exe)
                hit = next((o for o in owns if rel and covers(o, rel)), None)
                if hit:
                    self.add("gate-owned", w, f"the task owns its own gate ('{hit}' covers {rel}); "
                             "a worker that can edit its gate has no gate")
        if not spec_mod.good_timeout(gate.get("timeout_s")):
            self.add("bad-gate", w, "gate.timeout_s must be a finite number above 0")
        try:
            spec_mod.exit_map(gate.get("exit_map"), w)
        except spec_mod.SpecError as exc:
            self.add("bad-exit-map", w, str(exc).split(": ", 1)[-1])
        try:
            spec_mod.env_names(gate.get("env"), w)
        except spec_mod.SpecError as exc:
            self.add("bad-gate-env", w, str(exc).split(": ", 1)[-1])

    def check_budget(self, b: Any, w: str) -> None:
        if b is None:
            return
        if not isinstance(b, dict):
            self.add("bad-budget", w, "budget must be an object")
            return
        n = b.get("max_attempts", 2)
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MAX_ATTEMPTS:
            self.add("bad-budget", w, f"budget.max_attempts {json.dumps(n)} must be 1 to {MAX_ATTEMPTS}")
        for key in ("max_tokens", "max_budget_usd"):
            v = b.get(key)
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0):
                self.add("bad-budget", w, f"budget.{key} must be a number above 0, or null")

    def check_routing(self, rt: Any, w: str) -> None:
        if not isinstance(rt, dict) or not rt:
            self.add("bad-routing", w, "routing, when present, must be an object naming a lane, or an engine and model")
            return
        from harnesslib import registry as reg_mod

        reg = self.registry()
        lanes, engines = reg_mod.merged_section(reg, "lanes"), reg_mod.merged_section(reg, "engines")
        models = reg_mod.merged_section(reg, "models")
        lane = None
        if "lane" in rt:
            lane = lanes.get(rt["lane"]) if isinstance(rt["lane"], str) else None
            if lane is None:
                self.add("unknown-lane", w, f"routing.lane {json.dumps(rt['lane'])} is not a registry lane; "
                         f"known: {', '.join(sorted(lanes)) or 'none'}")
                return
        engine = rt.get("engine") or (lane or {}).get("engine")
        model = rt.get("model") or (lane or {}).get("model")
        model_id = (models.get(model) or {}).get("id", model) if isinstance(model, str) else model
        kind = (engines.get(engine) or {}).get("kind") if isinstance(engine, str) else None
        if kind != "native" and not self.exact_id(model_id, models):
            self.add("alias-model", w, f"routing resolves to model {json.dumps(model_id)} on engine "
                     f"{json.dumps(engine)}: an alias or unset. Pin an exact model ID: aliases resolve "
                     "differently by plan and CLI version, and print mode shows no consent prompt")

    @staticmethod
    def exact_id(model: Any, models: Dict[str, Dict[str, Any]]) -> bool:
        from harnesslib import registry as reg_mod

        if not isinstance(model, str) or not model.strip():
            return False
        aliases = {m.get("alias") for m in models.values() if m.get("alias")}
        return model not in reg_mod.NOT_IDS and model not in aliases

    @staticmethod
    def why_unseen(path: str, section: List[str]) -> str:
        """For a path the header names and lint did not find in a section: what hid it, when
        the path does stand there in backticks."""
        on = [line for line in section if f"`{path}`" in line or f"` {path} `" in line]
        if not on:
            return ""
        if any(unreadable(line) for line in on):
            return (": it stands on a line whose code spans lint cannot read (an escaped or doubled "
                    "backtick, or one left open)")
        return ": it stands only on a line that an HTML comment marker (<!-- or -->) hides"

    def check_prose(self, spec: Spec) -> None:
        w, cfg = spec.rel, self.cfg
        titles = [t for t, _ in spec.sections]
        required = cfg["required_sections"]
        for name in required:
            if name not in titles:
                self.add("missing-section", w, f"no '## {name}' section (CONTRACTS.md §1.2)")
        present = [t for t in titles if t in required]
        expected = [t for t in required if t in present]
        if present != expected:
            self.add("section-order", w, f"sections out of order: {', '.join(present)}; expected {', '.join(expected)}")
        h = spec.header or {}
        may_change = spec.section("You may change")
        if may_change is not None and isinstance(h.get("owns"), list):
            named = code_spans(shown_lines(may_change))
            for o in h["owns"]:
                if isinstance(o, str) and o not in named:
                    self.add("owns-not-in-prose", w, f"owns '{o}' is not listed in 'You may change'"
                             f"{self.why_unseen(o, may_change)} (D16)")
            for p in code_spans(may_change):  # one inside a comment too: lint cannot be sure nobody sees it
                if p not in h["owns"] and p != spec.rel:
                    self.add("prose-not-in-owns", w, f"'You may change' lists '{p}', which owns does not (D16)")
            for line in may_change:
                if unreadable(line):
                    self.add("prose-not-in-owns", w, "'You may change' has a line whose code spans lint cannot "
                             f"read, so it cannot say every path on it is owned: '{r.clip(line.strip(), 80)}'. "
                             "Write each path in one pair of backticks, with no escaped or doubled backtick "
                             "on the line (D16)")
        read_first = spec.section("Read first")
        if read_first is not None and isinstance(h.get("read_first"), list):
            named = code_spans(shown_lines(read_first))
            for p in h["read_first"]:
                if good_read_first(p) and p not in named:
                    self.add("read-first-not-in-prose", w, f"read_first '{p}' is not in the 'Read first' section"
                             f"{self.why_unseen(p, read_first)} (D16)")
        for label, key, cid in (("Status", "status", "status-mismatch"), ("Branch", "branch", "branch-mismatch")):
            if not isinstance(h.get(key), str):
                continue
            for prose in prose_fields(spec.preamble, label):
                if "`" in prose:
                    self.add(cid, w, f"the {label} line says '{prose}', with a backtick left over; write the "
                             f"value plain or in one pair of backticks (the header says '{h[key]}') (D16)")
                elif prose.lower() != h[key].lower():
                    self.add(cid, w, f"the {label} line says '{prose}', the header says '{h[key]}' (D16)")
        done = spec.section("Done when")
        exempt = [s.lower() for s in cfg["done_when_exempt"]]
        for item in bullets(done or []):
            if not BACKTICK.search(item) and not any(e in item.lower() for e in exempt):
                self.add("done-when-no-command", w, f"Done-when item has no backticked command: "
                         f"'{r.clip(item.removeprefix('[ ] ').removeprefix('[x] '), 80)}'")
        end = cfg["brief_ends_at"]
        brief = []
        for title, body in spec.sections:
            if title == end:
                break
            brief.append((title, body))
        for title, body in brief:
            low = "\n".join(body).lower()
            for phrase in cfg["pointer_phrases"]:
                if phrase.lower() in low:
                    self.add("pointer-phrase", w, f"'{phrase}' in '{title}': the order must stand alone, "
                             "with nothing from chat assumed")
        for item in numbered(spec.section("Build") or []):
            if not names_a_file(item):
                self.add("build-no-file", w, f"Build item names no file: '{r.clip(item, 80)}'")

    # ---- batch and lane files ---------------------------------------------------------

    def check_batch(self, specs: List[Spec], parallel: bool) -> None:
        ids: Dict[str, List[str]] = {}
        for s in specs:
            if s.header and isinstance(s.header.get("id"), str):
                ids.setdefault(s.header["id"], []).append(s.rel)
        for tid, where in sorted(ids.items()):
            if len(where) > 1:
                self.add("duplicate-id", "batch", f"id '{tid}' is used by {len(where)} specs: {', '.join(where)}")
        live = [s for s in specs if s.header and (parallel or s.header.get("status") in OPEN_STATUSES)]
        for i, a in enumerate(live):
            for b in live[i + 1:]:
                for pa in a.header.get("owns") or []:
                    for pb in b.header.get("owns") or []:
                        if isinstance(pa, str) and isinstance(pb, str) and (covers(pa, pb) or covers(pb, pa)):
                            shared = pa if covers(pb, pa) else pb
                            msg = (f"'{shared}' is owned by {a.rel} and {b.rel}. They cannot run in parallel; "
                                   "split the file or run them one after the other")
                            if parallel:
                                self.add("shared-owner", "batch", msg)
                            else:
                                self.findings.append(Finding("shared-owner", "batch", msg + " (warning: not run with --parallel)", "warning"))
        for s in specs:
            for o in (s.header or {}).get("owns") or []:
                for other in specs:
                    if other is not s and isinstance(o, str) and not os.path.isabs(other.rel) and covers(o, other.rel):
                        self.add("owns-spec", s.rel, f"owns '{o}' covers the spec {other.rel} (D54)")
        if parallel:
            for s in specs:
                if s.header is not None and s.header.get("parallel_safe") is not True:
                    self.add("not-parallel-safe", s.rel, "parallel_safe is not true, and the batch was given as --parallel")

    def check_agents(self) -> int:
        """The generated lane files: each names an exact model ID and an effort (D41). Returns how many."""
        from harnesslib import registry as reg_mod

        pattern = self.cfg["agents_glob"]
        folder = os.path.join(self.root, os.path.dirname(pattern))
        names = sorted(n for n in os.listdir(folder) if fnmatch.fnmatch(n, os.path.basename(pattern))) \
            if os.path.isdir(folder) else []
        models = reg_mod.merged_section(self.registry(), "models") if names else {}
        by_id = {m.get("id", k): m for k, m in models.items()}
        for name in names:
            rel = os.path.dirname(pattern) + "/" + name
            try:
                with open(os.path.join(folder, name), encoding="utf-8") as fh:
                    front = frontmatter(fh.read())
            except (OSError, UnicodeDecodeError) as exc:
                raise LintError(f"cannot read lane file {rel}: {exc}")
            model, effort = front.get("model"), front.get("effort")
            if not model:
                self.add("agent-no-model", rel, "no model in the frontmatter; the lane would inherit the session's")
            elif not self.exact_id(model, models):
                self.add("agent-alias-model", rel, f"model '{model}' is an alias, not an exact ID (D41)")
            elif model not in by_id:
                self.add("agent-unknown-model", rel, f"model '{model}' is not a registry model; run `harness registry sync`")
            if not effort:
                self.add("agent-no-effort", rel, "no effort in the frontmatter; the spawn would run at the session's (D41)")
            elif model in by_id and effort not in (by_id[model].get("efforts") or []):
                self.add("agent-bad-effort", rel, f"effort '{effort}' is not one of the model's: "
                         f"{', '.join(by_id[model].get('efforts') or []) or 'none'}")
        return len(names)


class LintError(Exception):
    """A file or config layer cannot be read: lint cannot judge (exit 3)."""


def frontmatter(text: str) -> Dict[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    out: Dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if ":" in line and not line.startswith((" ", "#")):
            key, _, val = line.partition(":")
            out[key.strip()] = val.strip().strip('"').strip("'")
    return out


def spec_files(folder: str, pattern: str) -> List[str]:
    rx = re.compile(pattern)
    return sorted(os.path.join(folder, n) for n in os.listdir(folder) if rx.match(n)) if os.path.isdir(folder) else []


def main(argv: List[str]) -> int:
    import argparse

    from harnesslib.repo import find_root

    ap = argparse.ArgumentParser(prog="harness lint", description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", help="spec files or task folders (default: the project's tasks_dir, "
                    "and the lane files)")
    ap.add_argument("--parallel", action="store_true", help="the specs given are one parallel batch: shared "
                    "owners are errors and every spec must be parallel_safe")
    ap.add_argument("--agents", action="store_true", help="also check the generated lane files (default with no paths)")
    ap.add_argument("--root", help="project root (default: the git checkout holding the first path, or the "
                    "current directory)")
    ap.add_argument("--json", action="store_true", help="print one JSON object: verdict, result, counts, findings")
    args = ap.parse_args(argv)

    def out(code: int, result: str, findings: List[Finding], extra: Optional[Dict[str, Any]] = None) -> int:
        result = r.clip_ids(result)
        if args.json:
            print(json.dumps(dict({"verdict": r.NAMES[code], "result": result,
                                   "findings": [vars(f) for f in findings]}, **(extra or {}))))
            return code
        stream = sys.stdout if code == r.PASS else sys.stderr
        for f in findings:
            print(f, file=stream)
        print(result, file=stream)
        return code

    start = args.paths[0] if args.paths else os.getcwd()
    start = start if os.path.isdir(start) else os.path.dirname(os.path.abspath(start))
    root = os.path.abspath(args.root or find_root(start) or os.getcwd())
    try:
        loaded = config.load("lint", root)
    except config.LoadError as exc:
        return out(r.ERROR, f"ERROR lint: {exc}", [])
    if loaded.personal_error:
        return out(r.ERROR, f"ERROR lint: {loaded.personal_error}", [])
    if config.errors(config.owner("lint").config_check(loaded.values)):
        bad = config.errors(loaded.findings)
        return out(r.ERROR, "ERROR lint: the lint settings are invalid; run `harness config check lint`", bad)
    cfg = loaded.values
    linter = Linter(root, cfg)
    try:
        files: List[str] = []
        for p in args.paths or [os.path.join(root, *cfg["tasks_dir"].strip("/").split("/"))]:
            if os.path.isdir(p):
                files.extend(spec_files(p, cfg["spec_file_pattern"]))
            elif args.paths:
                if not os.path.isfile(p):
                    raise LintError(f"no such spec: {p}")
                files.append(os.path.abspath(p))
        specs = [linter.read(f) for f in files]
        for s in specs:
            linter.check(s)
        linter.check_batch(specs, args.parallel)
        n_agents = linter.check_agents() if (args.agents or not args.paths) else None
    except LintError as exc:
        return out(r.ERROR, f"ERROR lint: {exc}", linter.findings)

    errs = config.errors(linter.findings)
    warns = [f for f in linter.findings if f.severity == "warning"]
    what = f"{len(specs)} spec(s)" + (f", {n_agents} lane file(s)" if n_agents is not None else "")
    advisory = cfg["mode"] == "advisory"
    if errs and not advisory:
        bad = len({f.where for f in errs})
        code, result = r.FAIL, f"FAIL lint: {what}; {len(errs)} error(s) in {bad} file(s): {config.counts(errs)}"
    else:
        code = r.PASS
        result = f"PASS lint: {what}, {len(warns)} warning(s)"
        if errs:
            result += f"; advisory mode (D59): {len(errs)} error(s) not enforced: {config.counts(errs)}"
    return out(code, result, linter.findings, {"specs": [s.rel for s in specs], "lane_files": n_agents,
                                                "errors": len(errs), "warnings": len(warns), "mode": cfg["mode"]})
