"""Read a task spec's `harness-spec` header block (docs/harness/CONTRACTS.md §1.1).

Only what the gate runner needs is checked here; full spec lint is `harness lint` (B3).
"""
from __future__ import annotations

import math
import os
import re
from typing import Any, Dict, List, Optional

from harnesslib import strictjson


class SpecError(Exception):
    """The spec cannot be read: the gate cannot judge (exit 3)."""


def read_header(path: str) -> Dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError as exc:
        raise SpecError(f"cannot read spec {path}: {exc.strerror}")
    except UnicodeDecodeError:
        raise SpecError(f"spec {path} is not UTF-8")
    start = next((i for i, line in enumerate(lines) if line.strip() == "```harness-spec"), None)
    if start is None:
        raise SpecError(f"{path} has no harness-spec block")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].strip() == "```"), None)
    if end is None:
        raise SpecError(f"{path}: harness-spec block is not closed")
    try:
        header = strictjson.loads("\n".join(lines[start + 1:end]))
    except ValueError as exc:
        raise SpecError(f"{path}: harness-spec block is not valid JSON: {exc}")
    if not isinstance(header, dict):
        raise SpecError(f"{path}: harness-spec block is not a JSON object")
    return header


def gate_fields(header: Dict[str, Any], path: str) -> Dict[str, Any]:
    """The fields `harness gate` needs, type-checked."""
    task_id = header.get("id")
    gate = header.get("gate")
    owns = header.get("owns", [])
    if not isinstance(task_id, str) or not task_id:
        raise SpecError(f"{path}: harness-spec has no string 'id'")
    if not isinstance(gate, dict):
        raise SpecError(f"{path}: harness-spec has no 'gate' object")
    argv = gate.get("argv")
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) and a for a in argv):
        raise SpecError(f"{path}: gate.argv must be a non-empty list of strings")
    timeout = gate.get("timeout_s")
    if not good_timeout(timeout):
        raise SpecError(f"{path}: gate.timeout_s must be a finite number above 0")
    if not isinstance(owns, list) or not all(isinstance(o, str) for o in owns):
        raise SpecError(f"{path}: owns must be a list of paths")
    return {"id": task_id, "argv": argv, "timeout_s": timeout, "owns": owns, "name": gate.get("name"),
            "exit_map": exit_map(gate.get("exit_map"), path), "env": env_names(gate.get("env"), path)}


def good_timeout(value: Any) -> bool:
    """A number above 0 that is finite (I01, RV): NaN and infinity would reach the process
    wait and come back as a traceback, outside the verdict contract."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:  # a JSON integer has no size limit, and one too large for a float overflows here (RV-3)
        return math.isfinite(value) and value > 0
    except OverflowError:
        return False


ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def env_names(raw: Any, path: str) -> List[str]:
    """gate.env: names of environment variables this gate needs beyond the gate config's
    allowlist (F01, RV). Optional; the runner sets HARNESS_*, so a spec cannot name them."""
    if raw is None:
        return []
    if not isinstance(raw, list) or not all(isinstance(n, str) for n in raw):
        raise SpecError(f"{path}: gate.env must be a list of environment variable names")
    for name in raw:
        if not ENV_NAME.match(name):
            raise SpecError(f"{path}: gate.env name {name!r} is not an environment variable name")
        if name.upper().startswith("HARNESS_"):
            raise SpecError(f"{path}: gate.env cannot name {name}; the runner sets HARNESS_* itself")
    return list(raw)


def exit_map(raw: Any, path: str) -> Dict[int, str]:
    """gate.exit_map: the wrapped tool's own exit codes translated to FAIL or ERROR (D43).

    Keys are exit codes as strings ("2"), values "FAIL" or "ERROR". Exit 0 is the only
    pass, so 0 cannot be mapped and nothing maps to PASS."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise SpecError(f"{path}: gate.exit_map must be an object of exit code to FAIL or ERROR")
    out: Dict[int, str] = {}
    for key, verdict in raw.items():
        try:
            code = int(key)
        except ValueError:
            raise SpecError(f"{path}: gate.exit_map key '{key}' is not an exit code")
        if code == 0:
            raise SpecError(f"{path}: gate.exit_map cannot map exit 0; it is the only pass")
        if verdict not in ("FAIL", "ERROR"):
            raise SpecError(f"{path}: gate.exit_map maps {key} to {verdict!r}; only FAIL or ERROR")
        out[code] = verdict
    return out


def checkout_of(spec_path: str) -> Optional[str]:
    """The git checkout that holds the spec: the base a repo-relative gate.argv[0] resolves against (D53)."""
    from harnesslib.repo import find_root

    return find_root(os.path.dirname(os.path.abspath(spec_path)))


def resolve_gate(argv0: str, checkout: Optional[str]) -> Optional[str]:
    """gate.argv[0] as an absolute path (D53): an absolute path as given; a repo-relative one joined
    to the checkout that holds the spec, never the task's worktree. None when it is relative and
    there is no checkout to resolve it against."""
    if os.path.isabs(argv0):
        return argv0
    if not checkout:
        return None
    return os.path.normpath(os.path.join(checkout, *argv0.split("/")))
