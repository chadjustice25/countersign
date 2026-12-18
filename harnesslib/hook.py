"""`harness hook <name>`: Claude Code hook adapters around harness verbs (docs/HARNESS_DESIGN.md §9).

A gate is never wired straight into a hook: in Claude Code a hook's exit 1 does not block,
so a raw FAIL would be ignored. `adapt` maps a gate verdict to the hook's output
(CONTRACTS.md §2.5), per mode from .harness/project.json:
  PASS                  exit 0, silent
  FAIL, enforce         exit 2, detail and result line on stderr (shown to the model)
  FAIL, report          exit 0, result line to the user, detail as additionalContext
  ERROR                 exit 0, result line to the user, and to the model framed as not its fault
                        (D38); never blocks, never burns a retry
Exit 2 reaches the model only on some events (hooks docs, checked 2026-10-24): it blocks
PreToolUse, feeds back after PostToolUse, and keeps Stop and SubagentStop running. On
SessionStart it reaches only the user, so FAIL there is reported as context instead.
The adapter itself fails open and says so: any fault inside it is an ERROR message, exit 0.

Hooks are opt-in per project: nothing runs unless .harness/project.json exists. Settings come
from the three project.json layers (`harness config show project`, harnesslib/project.py); a
personal layer may only change `notify` and raise a `mode`, and one that tries more is not applied.
  {"hooks": {"post-tool-use-validate": {"mode": "report", "notify": ["file", "mac", "push"],
      "outputs": [{"glob": "docs/research/*/findings/*.json", "rules": "research-lane"}]}}}
Globs match the path relative to the project root; `*` also matches `/`.

A hook's warning to the user is gone in about a second (observed 2026-10-24), so every FAIL
and ERROR also goes to the channels in "notify" (default ["file"]):
  file   one JSON line in .harness/notes/hooks.jsonl (the directory ignores itself in git)
  mac    a macOS banner via osascript, started and not waited for
         (HARNESS_MAC_NOTIFY_CMD replaces osascript; selftest points it at a stub)
  push   a line in the model's copy of the note asking it to push the result line to the
         user's devices
"""
from __future__ import annotations

import fnmatch
import json
import os
import sys
from typing import Any, Callable, Dict, List, Optional, Tuple

from harnesslib import result as r
from harnesslib import project as proj
from harnesslib.project import CHANNELS, MODES

PUSH_LINE = "harness: send the user a push notification with this result line (project setting notify: push)"
NOTES_FILE = os.path.join(".harness", "notes", "hooks.jsonl")
EXIT2_REACHES_MODEL = {"PreToolUse", "PostToolUse", "Stop", "SubagentStop"}
CONTEXT_EVENTS = {"PostToolUse", "SessionStart"}

ERROR_LINE = ("harness: this check could not judge the file; it is not a fault in your work. Do not change "
              "the harness or its gate to get past it; tell the user this result line")

HookOutput = Tuple[int, str, str]  # exit code, stdout, stderr


def error_output(event: Optional[str], result: str, push: bool = False) -> HookOutput:
    """ERROR never blocks. The user gets the result line; on events whose context reaches the model,
    the model gets it too, framed as not its fault (D38), so it never takes an unjudged file as checked."""
    out: Dict[str, Any] = {"systemMessage": result}
    if event in CONTEXT_EVENTS:
        lines = ([PUSH_LINE] if push else []) + [ERROR_LINE, result]
        out["hookSpecificOutput"] = {"hookEventName": event, "additionalContext": "\n".join(lines)}
    return 0, json.dumps(out), ""


def adapt(event: str, mode: str, code: int, detail: List[str], result: str, push: bool = False) -> HookOutput:
    if code == r.PASS or mode == "off":
        return 0, "", ""
    if code == r.ERROR:
        return error_output(event, result, push)
    body = "\n".join(([PUSH_LINE] if push else []) + detail[-r.MAX_DETAIL:] + [result])
    if mode == "enforce" and event in EXIT2_REACHES_MODEL:
        return 2, "", body + "\n"
    out: Dict[str, Any] = {"systemMessage": result}
    if event in CONTEXT_EVENTS:
        out["hookSpecificOutput"] = {"hookEventName": event,
                                     "additionalContext": f"harness {mode} note (not blocking):\n{body}"}
    return 0, json.dumps(out), ""


def read_back(exit_code: int, stdout: str, stderr: str) -> str:
    """The verdict a hook's output carries: PASS, FAIL, ERROR, or BAD when it carries none."""
    if exit_code == 2:
        lines = stderr.strip().splitlines()
        line = r.parse(lines[-1]) if lines else None
        return line.verdict if line and line.verdict == "FAIL" else "BAD"
    if exit_code != 0:
        return "BAD"
    if not stdout.strip():
        return "PASS"
    try:
        msg = json.loads(stdout).get("systemMessage", "")
    except (ValueError, AttributeError):
        return "BAD"
    line = r.parse(msg) if isinstance(msg, str) else None
    return line.verdict if line and line.verdict != "PASS" else "BAD"


def message_of(code: int, stdout: str, stderr: str) -> str:
    """The result line a non-silent hook output carries, for the notify channels."""
    if code == 2:
        lines = stderr.strip().splitlines()
        return lines[-1] if lines else ""
    try:
        msg = json.loads(stdout).get("systemMessage", "")
    except (ValueError, AttributeError):
        return stdout.strip()
    return msg if isinstance(msg, str) else ""


def ensure_ignored_dir(path: str) -> None:
    """Create path, with a .gitignore of `*` so nothing in it is ever committed or dirty."""
    os.makedirs(path, exist_ok=True)
    ignore = os.path.join(path, ".gitignore")
    if not os.path.exists(ignore):
        with open(ignore, "w", encoding="utf-8") as fh:
            fh.write("*\n")


def notify(project: str, name: str, channels: List[str], message: str, path: Optional[str],
           env: Dict[str, str]) -> None:
    """Send a FAIL or ERROR to the file and mac channels; never raises (the hook must not break)."""
    import datetime
    import subprocess

    if "file" in channels:
        try:
            notes = os.path.join(project, NOTES_FILE)
            ensure_ignored_dir(os.path.dirname(notes))
            line = {"ts": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "hook": name,
                    "verdict": message.split(" ", 1)[0], "result": message, "path": path}
            with open(notes, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(line) + "\n")
        except OSError:
            pass
    if "mac" in channels:
        cmd = env.get("HARNESS_MAC_NOTIFY_CMD")
        if cmd:
            argv = [cmd, message, f"harness {name}"]
        elif sys.platform == "darwin":
            argv = ["osascript", "-e", "on run argv", "-e",
                    "display notification (item 1 of argv) with title (item 2 of argv)", "-e", "end run",
                    message, f"harness {name}"]
        else:
            return
        try:
            subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass


def channels_of(settings: Optional[Dict[str, Any]]) -> List[str]:
    chosen = (settings or {}).get("notify", ["file"])
    if not isinstance(chosen, list) or any(c not in CHANNELS for c in chosen):
        raise ValueError(f"notify must be a list drawn from {', '.join(CHANNELS)}")
    return chosen


def error(name: str, text: str, event: Optional[str] = None) -> HookOutput:
    return error_output(event, f"ERROR hook-{name}: {r.clip(text)}")


def project_config(project: str) -> Optional[Dict[str, Any]]:
    """None when the project has not opted in; raises ValueError when a committed layer is broken."""
    return proj.settings(project)


def hook_settings(cfg: Optional[Dict[str, Any]], name: str) -> Optional[Dict[str, Any]]:
    hooks = (cfg or {}).get("hooks") or {}
    settings = hooks.get(name) if isinstance(hooks, dict) else None
    if settings is None:
        return None
    if not isinstance(settings, dict) or settings.get("mode") not in MODES:
        raise ValueError(f"hooks.{name}.mode must be one of {', '.join(MODES)}")
    return settings


def post_tool_use_validate(payload: Dict[str, Any], env: Dict[str, str]) -> HookOutput:
    """After Write or Edit: validate the file when it matches a configured output glob."""
    from harnesslib.validate import validate

    name = "post-tool-use-validate"
    project = env.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()
    settings = hook_settings(project_config(project), name)
    if not settings or settings["mode"] == "off":
        return 0, "", ""
    tool_input = payload.get("tool_input") or {}
    path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(path, str) or not path:
        return 0, "", ""
    full = os.path.realpath(os.path.join(project, path))
    rel = os.path.relpath(full, os.path.realpath(project)).replace(os.sep, "/")
    if rel.startswith("../"):
        return 0, "", ""
    rules = next((o.get("rules") for o in settings.get("outputs", [])
                  if isinstance(o, dict) and fnmatch.fnmatchcase(rel, str(o.get("glob", "")))), None)
    if not rules:
        return 0, "", ""
    if not os.path.isfile(full):
        return 0, "", ""  # deleted or moved since the write; nothing to keep
    code, lines, result = validate([full], rules)
    return adapt(payload.get("hook_event_name") or "PostToolUse", settings["mode"], code, lines, result,
                 push="push" in channels_of(settings))


HOOKS: Dict[str, Callable[[Dict[str, Any], Dict[str, str]], HookOutput]] = {
    "post-tool-use-validate": post_tool_use_validate,
}


def run(name: str, stdin_text: str, env: Dict[str, str]) -> HookOutput:
    if name not in HOOKS:
        return error(name, f"no such hook; known: {', '.join(sorted(HOOKS))}")
    payload: Dict[str, Any] = {}
    try:
        payload = json.loads(stdin_text)
        if not isinstance(payload, dict):
            raise ValueError("hook input is not a JSON object")
        output = HOOKS[name](payload, env)
    except Exception as exc:  # noqa: BLE001  fail open, visibly
        event = payload.get("hook_event_name") if isinstance(payload, dict) else None
        output = error(name, f"{type(exc).__name__}: {exc}", event if isinstance(event, str) else None)
    if output[0] == 0 and not output[1]:
        return output
    project = env.get("CLAUDE_PROJECT_DIR") or (payload.get("cwd") if isinstance(payload, dict) else None) \
        or os.getcwd()
    try:
        channels = channels_of(hook_settings(project_config(project), name))
    except (ValueError, OSError):
        channels = ["file"]  # a broken config still leaves a record
    tool_input = payload.get("tool_input") if isinstance(payload, dict) else None
    path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    notify(project, name, channels, message_of(*output), path if isinstance(path, str) else None, env)
    return output


def main(argv: List[str]) -> int:
    if len(argv) != 1:
        print("usage: harness hook <name>   (hook input JSON on stdin)\nhooks: " + ", ".join(sorted(HOOKS)),
              file=sys.stderr)
        return 3
    code, out, err = run(argv[0], sys.stdin.read(), dict(os.environ))
    if out:
        print(out)
    if err:
        sys.stderr.write(err)
    return code
