"""`harness validate`: check JSON or JSONL files against a declarative rule set.

A rule set is a JSON file in harness/rules/. Its "record" schema applies to every
record (an element of a JSON array, or a line of a JSONL file); "unique" checks a
field across every record in every file given, so one call over all of a run's
lane files is also the claim registry. Contract: docs/harness/CONTRACTS.md §3, §5.

Schema keywords (a small subset of JSON Schema, plus four of our own):
  type, const, enum, pattern, format (date|datetime|url), minimum, maximum,
  min_length, min_items, required, properties, additional_properties, items,
  all_of, if/then, switch {on, cases}, all_null [keys], reject, $ref "#name",
  repo_source {path, commit, require_urls}: a cited local file resolves in git (D23).
  id, message and severity label the findings a node and its children produce,
  so a negative control can assert its exact reason.
  Always, whatever the schema says (RV): a number must be finite (finding `finite`), a
  `date` or `datetime` must be a real calendar moment (`format`), and the input is read as
  standard JSON (NaN and Infinity are parse errors). A file that cannot be read or is not
  UTF-8 is ERROR, with no contents echoed.

Exit codes follow the gate contract: 0 PASS, 1 FAIL, 3 ERROR. A finding of severity
"infra" (the check could not judge, e.g. a file is upstream but not pulled) gives ERROR
when there are no errors.
"""
from __future__ import annotations

import datetime
import json
import math
import os
import posixpath
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

from harnesslib.repo import Repo, find_root
from harnesslib.result import ERROR, FAIL, PASS  # noqa: F401  (selftest reads them from here)
from harnesslib import strictjson
from harnesslib import result as r

RULES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rules")

# ASCII digits only, matched in full (`fullmatch`): `\d` takes other scripts' digits and `$` matches
# before a final newline, and the scoreboard's parser reads neither (RV-2).
DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
DATETIME_RE = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2})T([0-9]{2}):([0-9]{2})(?::([0-9]{2})(\.[0-9]+)?)?(?:[+-]([0-9]{2}):([0-9]{2})|Z)")


def calendar_problem(text: str) -> Optional[str]:
    """Why a string already in the date or datetime shape is not a real moment, or None (I02, RV).

    The shape check alone let `2026-02-30T12:00:00-08:00` through, and the scoreboard then
    dropped the record from its sums because it could not parse the time."""
    try:
        datetime.date.fromisoformat(text[:10])
    except ValueError:
        return f"{text[:10]} is not a calendar date"
    m = DATETIME_RE.fullmatch(text)
    if m:
        hour, minute, second = int(m.group(2)), int(m.group(3)), int(m.group(4) or 0)
        if hour > 23 or minute > 59 or second > 59:
            return f"{text[11:]} has a time of day out of range"
        if m.group(6) is not None and (int(m.group(6)) > 23 or int(m.group(7)) > 59):
            return f"{text} has an offset out of range"
        try:  # what every reader of the log uses (scoreboard.parse_ts); a time it cannot read is not accepted
            datetime.datetime.fromisoformat(text)
        except ValueError:
            return f"{text} is not a time the harness's readers can parse"
    return None


class ReadError(Exception):
    """A file to validate cannot be read or decoded: the gate cannot judge it (exit 3, I06)."""



class RuleError(Exception):
    """The rule set itself is broken: the gate cannot judge (exit 3)."""


class Finding:
    def __init__(self, severity: str, rule: str, where: str, path: str, message: str):
        self.severity, self.rule, self.where, self.path, self.message = severity, rule, where, path, message

    def __str__(self) -> str:
        tag = f"{self.severity}: " if self.severity != "error" else ""
        return f"{self.where}: {tag}{self.rule}: {self.path}: {self.message}"


class Label:
    """The id, message and severity inherited by findings below a schema node."""

    def __init__(self, rule: Optional[str] = None, message: Optional[str] = None, severity: str = "error"):
        self.rule, self.message, self.severity = rule, message, severity

    def under(self, schema: Dict[str, Any]) -> "Label":
        if not any(k in schema for k in ("id", "message", "severity")):
            return self
        return Label(schema.get("id", self.rule), schema.get("message", self.message),
                     schema.get("severity", self.severity))


def type_name(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    return "object"


def is_type(v: Any, t: str) -> bool:
    actual = type_name(v)
    return actual == t or (t == "number" and actual == "integer")


def short(v: Any) -> str:
    s = json.dumps(v, ensure_ascii=False)
    return s if len(s) <= 60 else s[:57] + "..."


class Checker:
    def __init__(self, rules: Dict[str, Any], repo: Optional[Repo] = None, shared: bool = False):
        self.defs = rules.get("defs", {})
        self.repo, self.shared = repo, shared
        self.findings: List[Finding] = []
        self.where = ""

    def emit(self, label: Label, keyword: str, path: str, detail: str) -> None:
        msg = f"{label.message} ({detail})" if label.message else detail
        self.findings.append(Finding(label.severity, label.rule or keyword, self.where, path, msg))

    def matches(self, node: Any, schema: Dict[str, Any]) -> bool:
        saved, self.findings = self.findings, []
        try:
            self.check(node, schema, "$", Label())
            return not any(f.severity == "error" for f in self.findings)
        finally:
            self.findings = saved

    def check(self, node: Any, schema: Dict[str, Any], path: str, inherited: Label) -> None:
        label = inherited.under(schema)

        if "$ref" in schema:
            name = schema["$ref"].lstrip("#")
            if name not in self.defs:
                raise RuleError(f"unknown $ref {schema['$ref']}")
            self.check(node, self.defs[name], path, label)

        if "type" in schema:
            types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
            if not any(is_type(node, t) for t in types):
                self.emit(label, "type", path, f"expected {'|'.join(types)}, got {type_name(node)} {short(node)}")
                return

        if "const" in schema and node != schema["const"]:
            self.emit(label, "const", path, f"expected {short(schema['const'])}, got {short(node)}")
        if "enum" in schema and node not in schema["enum"]:
            self.emit(label, "enum", path, f"{short(node)} not in {short(schema['enum'])}")
        if "reject" in schema:
            self.emit(label, "reject", path, f"value {short(node)}")

        if isinstance(node, str):
            if "pattern" in schema and not re.search(schema["pattern"], node):
                self.emit(label, "pattern", path, f"{short(node)} does not match {schema['pattern']}")
            if "min_length" in schema and len(node.strip()) < schema["min_length"]:
                self.emit(label, "min_length", path, f"string shorter than {schema['min_length']}: {short(node)}")
            fmt = schema.get("format")
            if fmt == "date" and not DATE_RE.fullmatch(node):
                self.emit(label, "format", path, f"{short(node)} is not YYYY-MM-DD")
            elif fmt == "datetime" and not DATETIME_RE.fullmatch(node):
                self.emit(label, "format", path, f"{short(node)} is not ISO 8601 with offset")
            elif fmt in ("date", "datetime") and calendar_problem(node):
                self.emit(label, "format", path, f"{short(node)}: {calendar_problem(node)}")
            elif fmt == "url" and not node.startswith("http"):
                self.emit(label, "format", path, f"{short(node)} does not start with http")

        if isinstance(node, float) and not math.isfinite(node):
            # NaN compares false with every bound, so it would pass minimum and maximum (I03, RV)
            self.emit(label, "finite", path, f"{node} is not a finite number")
        elif type_name(node) in ("integer", "number"):
            if "minimum" in schema and node < schema["minimum"]:
                self.emit(label, "minimum", path, f"{node} < {schema['minimum']}")
            if "maximum" in schema and node > schema["maximum"]:
                self.emit(label, "maximum", path, f"{node} > {schema['maximum']}")

        if isinstance(node, list):
            if "min_items" in schema and len(node) < schema["min_items"]:
                self.emit(label, "min_items", path, f"expected at least {schema['min_items']} item(s), got {len(node)}")
            if "items" in schema:
                for i, item in enumerate(node):
                    self.check(item, schema["items"], f"{path}[{i}]", label)

        if isinstance(node, dict):
            for key in schema.get("required", []):
                if key not in node:
                    self.emit(label, "required", path, f"missing key '{key}'")
            props = schema.get("properties", {})
            for key, sub in props.items():
                if key in node:
                    self.check(node[key], sub, f"{path}.{key}", label)
            if schema.get("additional_properties") is False:
                for key in node:
                    if key not in props:
                        self.emit(label, "unknown-key", path, f"unexpected key '{key}'")
            for key in schema.get("all_null", []):
                if node.get(key) is not None:
                    self.emit(label, "all_null", f"{path}.{key}", f"must be null here, got {short(node[key])}")
            if "repo_source" in schema:
                self.check_repo_source(node, schema["repo_source"], path)
            if "switch" in schema:
                sw = schema["switch"]
                case = sw["cases"].get(node.get(sw["on"])) if isinstance(node.get(sw["on"]), str) else None
                if case is not None:
                    self.check(node, case, path, label)

        for sub in schema.get("all_of", []):
            self.check(node, sub, path, label)
        if "if" in schema and self.matches(node, schema["if"]):
            self.check(node, schema["then"], path, label)


    def check_repo_source(self, node: Dict[str, Any], spec: Dict[str, Any], path: str) -> None:
        """Repo-relative citations must resolve in git, exactly, for everyone (D23)."""
        cited = node.get(spec["path"])
        if not isinstance(cited, str) or re.match(r"^https?://", cited):
            return
        at = f"{path}.{spec['path']}"
        say = lambda rule, msg, sev="error": self.emit(Label(rule, None, sev), rule, at, msg)  # noqa: E731
        local = cited[len("file://"):] if cited.startswith("file://") else cited
        if "\\" in local or re.match(r"^[A-Za-z]:", local):
            return say("windows-path", f"{short(cited)}: cite a repo-relative path with forward slashes")
        if local.startswith("/"):
            return say("absolute-path", f"{short(cited)} only exists on one machine; cite a repo-relative path",
                       "error" if self.shared else "warning")
        rel = posixpath.normpath(local)
        if rel.startswith("../") or rel == "..":
            return say("outside-repo", f"{short(cited)} points outside the repo")
        if self.repo is None:
            return say("no-repo", f"cannot resolve {short(cited)}: not in a git repo (pass --root)", "infra")
        commit = node.get(spec.get("commit", ""))
        if isinstance(commit, str) and commit:
            if not self.repo.has_commit(commit):
                return say("commit-unknown", f"commit {commit[:12]} is not in this clone; run: git fetch", "infra")
            if not self.repo.commit_has(commit, rel):
                return say("not-at-commit", f"{rel} does not exist at commit {commit[:12]}")
            content = self.repo.read(rel, commit)
        else:
            tracked = self.repo.tracked()
            if rel not in tracked:
                other = {t.lower(): t for t in tracked}.get(rel.lower())
                upstream = self.repo.upstream()
                if other:
                    say("case-mismatch", f"cited {rel}, the repo has {other} (CI and Linux are case-sensitive)")
                elif self.repo.on_disk(rel):
                    say("untracked", f"{rel} exists only in this working tree; commit it so others can read it")
                elif upstream and self.repo.commit_has(upstream, rel):
                    say("not-pulled", f"{rel} is upstream but not here; run: git pull", "infra")
                else:
                    say("not-in-repo", f"{rel} is not in the repo (as of the last fetch)")
                return
            content = self.repo.read(rel)
        if spec.get("require_urls") and content is not None:
            try:
                text = content.decode("utf-8")
            except UnicodeDecodeError:
                return say("binary-artifact", f"{rel} is binary; cite large or copyrighted files by URL or DOI instead", "warning")
            if not re.search(r"https?://", text):
                say("artifact-cites-no-urls", f"{rel} names no http(s) source URLs of its own")


def load_rules(name_or_path: str) -> Tuple[Dict[str, Any], str]:
    path = name_or_path if name_or_path.endswith(".json") else os.path.join(RULES_DIR, name_or_path + ".json")
    try:
        with open(path, encoding="utf-8") as fh:
            rules = json.load(fh)
    except (OSError, ValueError) as exc:
        raise RuleError(f"cannot load rule set {name_or_path}: {exc}")
    for key in ("name", "format", "record"):
        if key not in rules:
            raise RuleError(f"rule set {path} has no '{key}'")
    return rules, path


def read_records(path: str, fmt: str, checker: Checker) -> List[Tuple[str, Any]]:
    """Returns (location, record) pairs; a parse failure is a finding, not an exception."""
    base = os.path.basename(path)
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        raise ReadError(f"cannot read {path}: {exc.strerror}")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:  # the contents are never echoed: they may be anything
        line = raw[:exc.start].count(b"\n") + 1
        raise ReadError(f"{path} is not UTF-8 (line {line}, byte {exc.start})")
    if fmt == "jsonl":
        out = []
        for n, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                out.append((f"{base}:{n}", strictjson.loads(line)))
            except ValueError as exc:
                checker.findings.append(Finding("error", "parse", f"{base}:{n}", "$", f"invalid JSON: {exc}"))
        return out
    try:
        data = strictjson.loads(text)
    except ValueError as exc:
        checker.findings.append(Finding("error", "parse", base, "$", f"invalid JSON: {exc}"))
        return []
    if not isinstance(data, list):
        checker.findings.append(Finding("error", "parse", base, "$", f"expected a JSON array, got {type_name(data)}"))
        return []
    return [(f"{base}[{i}]", rec) for i, rec in enumerate(data)]


def check_filename(path: str, spec: Dict[str, Any], records: List[Tuple[str, Any]], checker: Checker) -> None:
    base = os.path.basename(path)
    m = re.match(spec["pattern"], base)
    if not m:
        checker.findings.append(Finding("error", "filename", base, "$", f"name does not match {spec['pattern']}"))
        return
    for field, how in spec.get("fields", {}).items():
        want = m.group(field)
        for where, rec in records:
            got = rec.get(field) if isinstance(rec, dict) else None
            ok = isinstance(got, str) and (got == want if how == "equals" else got.startswith(want))
            if not ok:
                checker.findings.append(Finding("error", "filename", where, f"$.{field}",
                                                f"{short(got)} does not match file name part '{want}' ({how})"))


def project_shared(root: Optional[str]) -> bool:
    """A repo whose .harness/project.json says {"shared": true} rejects absolute paths."""
    if not root:
        return False
    from harnesslib.config import committed_link
    linked = committed_link(os.path.join(root, ".harness", "project.json"))
    if linked:  # D105, LF-5: read here without the loader, so the loader's rule is applied here
        raise RuleError(f"{linked} is a link; .harness/project.json is a file in its repository, not a link, "
                        "so that a commit shows the settings that run [layer-link]")
    try:
        with open(os.path.join(root, ".harness", "project.json"), encoding="utf-8") as fh:
            return bool(json.load(fh).get("shared"))
    except (OSError, ValueError, AttributeError):
        return False


def validate(paths: List[str], rules_name: str, root: Optional[str] = None, discover_root: bool = True,
             shared: Optional[bool] = None) -> Tuple[int, List[str], str]:
    """Returns (exit code, detail lines, result line).

    Repo-relative citations resolve against `root`; by default the git repo holding the first file."""
    try:
        rules, _ = load_rules(rules_name)
    except RuleError as exc:
        return ERROR, [], f"ERROR validate-{rules_name}: {exc}"
    gate = f"validate-{rules['name']}"
    if root is None and discover_root and paths:
        root = find_root(os.path.dirname(os.path.abspath(paths[0])) or ".")
    try:
        is_shared = project_shared(root) if shared is None else shared
    except RuleError as exc:
        return ERROR, [], r.clip_ids(f"ERROR {gate}: {exc}")
    checker = Checker(rules, Repo(root) if root else None, is_shared)
    seen: Dict[Tuple[str, str], str] = {}
    n_records = 0
    try:
        for path in paths:
            if not os.path.isfile(path):
                return ERROR, [], f"ERROR {gate}: no such file {path}"
            records = read_records(path, rules["format"], checker)
            n_records += len(records)
            if "filename" in rules:
                check_filename(path, rules["filename"], records, checker)
            for where, rec in records:
                checker.where = where
                checker.check(rec, rules["record"], "$", Label())
                for u in rules.get("unique", []):
                    val = rec.get(u["field"]) if isinstance(rec, dict) else None
                    if not isinstance(val, str):
                        continue
                    first = seen.setdefault((u["field"], val), where)
                    if first != where:
                        checker.findings.append(Finding("error", u.get("id", "unique"), where, f"$.{u['field']}",
                                                        f"{short(val)} already used at {first}"))
    except RuleError as exc:
        return ERROR, [], f"ERROR {gate}: rule set broken: {exc}"
    except ReadError as exc:
        return ERROR, [], f"ERROR {gate}: {exc}"

    errors = [f for f in checker.findings if f.severity == "error"]
    warnings = [f for f in checker.findings if f.severity == "warning"]
    infra = [f for f in checker.findings if f.severity == "infra"]
    counts: Dict[str, int] = {}
    for f in errors:
        counts[f.rule] = counts.get(f.rule, 0) + 1
    by_rule = ", ".join(f"{r} x{c}" for r, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
    scope = f"{len(paths)} file(s), {n_records} record(s)"
    lines = [str(f) for f in errors + infra + warnings]
    if errors:
        bad_files = len({f.where.split(":")[0].split("[")[0] for f in errors})
        result = f"FAIL {gate}: {len(errors)} error(s) in {bad_files} of {len(paths)} file(s): {by_rule}"
        if len(result) > 300:
            result = result[:297] + "..."
        return FAIL, lines, result
    if infra:
        first = infra[0]
        return ERROR, lines, f"ERROR {gate}: could not judge {len(infra)} citation(s): {first.rule}: {first.message}"[:300]
    return PASS, lines, f"PASS {gate}: {scope}, 0 errors, {len(warnings)} warning(s)"


def main(argv: List[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="harness validate", description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--rules", required=True, help="rule set name in harness/rules/, or a path to one")
    ap.add_argument("--root", help="git repo that repo-relative citations resolve in (default: the repo holding the first file)")
    ap.add_argument("--shared", action="store_true", default=None,
                    help="treat absolute paths as errors (default: .harness/project.json \"shared\")")
    ap.add_argument("--max-findings", type=int, default=40, help="detail lines to print (default 40; 0 = all)")
    args = ap.parse_args(argv)
    code, lines, result = validate(args.files, args.rules, root=args.root, shared=args.shared)
    stream = sys.stdout if code == PASS else sys.stderr
    shown = lines if args.max_findings == 0 else lines[: args.max_findings]
    for line in shown:
        print(line, file=stream)
    if len(shown) < len(lines):
        print(f"... {len(lines) - len(shown)} more finding(s); --max-findings 0 shows all", file=stream)
    print(result, file=stream)
    return code
