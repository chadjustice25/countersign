"""Owner of `project.json` for `harness config` (D50 item 1): its checks, and what a personal layer may change.

Keys: `project` (the name evidence logs carry; default the checkout's folder name), `shared`
(true: absolute paths are errors in validated files), `notes`, and `hooks.<name>`: `mode`
(off, report, enforce), `notify` (channels from file, mac, push; default ["file"]) and
`outputs` ([{"glob", "rules"}]).

The project layer's presence is what opts a project in (CONFIG_OPT_IN): the harness layer
ships every hook off, and a personal layer never turns one on in a project that has not
opted in (HARNESS_DESIGN.md §16 rule 1).

A personal layer may set `hooks.<name>.notify` and raise `hooks.<name>.mode`, and nothing
else (§16 rule 2): lowering a mode (including by removing the hook), changing `outputs`, or
any other key is a project change, made in a commit that is reviewed. Checks, each with an
id a control can assert: bad-shape, unknown-hook, bad-mode, bad-notify, bad-outputs,
personal-lowers-mode, personal-not-allowed.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from harnesslib import config
from harnesslib.config import Finding

MODES = ("off", "report", "enforce")
CHANNELS = ("file", "mac", "push")
CONFIG_OPT_IN = True
ALLOWED = "a personal layer may set only hooks.<name>.notify and raise hooks.<name>.mode"


def settings(root: str) -> Optional[Dict[str, Any]]:
    """The project settings in effect, or None when the project has not opted in.

    Raises ValueError when a committed layer cannot be read; a personal layer that breaks a
    rule or cannot be read is left out (config.load), so it can never switch a hook off."""
    try:
        return config.load("project", root).effective
    except config.LoadError as exc:
        raise ValueError(str(exc))


def config_check(cfg: Dict[str, Any]) -> List[Finding]:
    from harnesslib.hook import HOOKS

    out: List[Finding] = []
    if "project" in cfg and not (isinstance(cfg["project"], str) and cfg["project"]):
        out.append(Finding("bad-shape", "project", "must be a non-empty string"))
    if "shared" in cfg and not isinstance(cfg["shared"], bool):
        out.append(Finding("bad-shape", "shared", "must be true or false"))
    hooks = cfg.get("hooks", {})
    if not isinstance(hooks, dict):
        return out + [Finding("bad-shape", "hooks", "must be an object keyed by hook name")]
    for name, s in sorted(hooks.items()):
        where = f"hooks.{name}"
        if name not in HOOKS:
            out.append(Finding("unknown-hook", where, f"no hook named '{name}'; known: {', '.join(sorted(HOOKS))}"))
        if not isinstance(s, dict):
            out.append(Finding("bad-shape", where, "must be an object"))
            continue
        if s.get("mode") not in MODES:
            out.append(Finding("bad-mode", f"{where}.mode", f"{json.dumps(s.get('mode'))} is not one of "
                               f"{', '.join(MODES)}"))
        notify = s.get("notify", ["file"])
        if not isinstance(notify, list) or any(c not in CHANNELS for c in notify):
            out.append(Finding("bad-notify", f"{where}.notify", f"must be a list drawn from {', '.join(CHANNELS)}"))
        outputs = s.get("outputs", [])
        if not isinstance(outputs, list) or any(
                not isinstance(o, dict) or not isinstance(o.get("glob"), str) or not isinstance(o.get("rules"), str)
                for o in outputs):
            out.append(Finding("bad-outputs", f"{where}.outputs", 'must be a list of {"glob": "...", "rules": "..."}'))
    return out


def mode_of(cfg: Dict[str, Any], name: str) -> str:
    hooks = cfg.get("hooks")
    hook = hooks.get(name) if isinstance(hooks, dict) else None
    mode = hook.get("mode") if isinstance(hook, dict) else None
    return mode if mode in MODES else "off"


def hook_names(cfg: Dict[str, Any]) -> List[str]:
    hooks = cfg.get("hooks")
    return list(hooks) if isinstance(hooks, dict) else []


def config_personal_check(committed: Dict[str, Any], personal: Dict[str, Any],
                          merged: Dict[str, Any]) -> List[Finding]:
    out: List[Finding] = []
    for name in sorted(set(hook_names(committed)) | set(hook_names(merged))):
        old, new = mode_of(committed, name), mode_of(merged, name)
        if MODES.index(new) < MODES.index(old):
            out.append(Finding("personal-lowers-mode", f"hooks.{name}.mode",
                               f"a personal layer may not lower hooks.{name}.mode ({old} -> {new}); "
                               "loosening is a project change, made in a commit"))
    for path, _ in config.leaves(personal):
        if path == ("notes",) or (len(path) == 3 and path[0] == "hooks" and path[2] in ("notify", "mode")):
            continue
        if path[:1] == ("hooks",) and len(path) <= 2 and any(f.id == "personal-lowers-mode" for f in out):
            continue  # removing a hook is reported as the mode it lowers
        out.append(Finding("personal-not-allowed", config.dotted(path),
                           f"{ALLOWED}; {config.dotted(path)} is a project change, made in a commit"))
    return out
