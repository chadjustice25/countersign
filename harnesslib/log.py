"""`harness log <kind>`: append one evidence-log record (docs/CONTRACTS.md §3).

Kinds:
  start     session_start: --model, --goal, --usage...; orchestrator and effort from the
            environment when Claude Code runs it (CLAUDECODE, CLAUDE_EFFORT)
  end       session_end: --usage..., --deliverable..., --concurrent; --abrupt when a later
            session closes one that never wrote its end (pass that one's --session-id)
  attempt   attempt: the gate group from `harness gate --json` (--gate-json FILE or -); the
            error signature, repeats and cycles are computed (D39, D40), and an attempt logged
            as retry when a kill rule is due is refused unless --coached says so
  reading   usage_reading: --usage..., --balance... and/or --key..., readings taken mid-session, so
            a pace stop can trigger during a session (D67); --key <provider> reads the harness's
            own key's cap, use and expiry from the provider (D69; the person runs it, D68 (6))
  override  override: --provider, --window, --reason, on the person's word only (D65); it
            expires at the window's next reset: weekly and daily from the registry, rolling
            from the reset given with that person's latest reading; --until HH:MM or an ISO time sets
            an earlier end, or the end of a window whose reset is unknown (a rolling window's
            is then at most its hours from now)
  append    any record type, as a JSON object (--record FILE, or stdin)

Common fields are filled in unless given: ts (now, with the local offset), session_id
(--session-id, else HARNESS_SESSION_ID, else CLAUDE_CODE_SESSION_ID), actor and machine
(--actor and --machine, else the identity file), project (.harness/project.json "project",
else the checkout's folder name). The identity file is one per person per machine:
~/.config/harness/identity.json, or the path in HARNESS_IDENTITY:
  {"actor": "Alex", "machine": "dev-host"}
Plan usage is --usage [provider[/plan]:]window=pct[@reset], pct a number or "unknown", reset
when the window next resets as the meter shows it (HH:MM, the next such time, or an ISO time;
a rolling window's reset moves, so it comes with the reading). The provider
defaults to the one that bills the session's model (--model on start; the session_start
record's model on end), the plan to that provider's `plan` in the registry (D50 item 2; a
person's plan name lives in their personal layer). An identity file's older "plan":
{"provider", "plan"} is still read when the registry gives neither. A balance is --balance
provider=usd (a prepaid account's money left, D66), on start, end or reading. swap_used_mb is
read from sysctl on macOS.

The file is <root>/.harness/log/<date>_<actor>_<session8>.jsonl (an existing file for the
session is reused whatever its date). root is --root, else the git checkout holding the
current directory; it must have opted in (.harness/project.json) and must not be a linked
worktree, because a deleted worktree takes its log with it (D18).

A record is appended only if it passes the evidence-log rule set and the session's order
(session_start first and once; nothing after session_end). Otherwise nothing is written:
FAIL (exit 1) when the record is wrong, ERROR (exit 3) when it could not be built. A log
with a damaged line (not UTF-8, not JSON, not an object) is ERROR and stays unchanged (I04);
records are read and written as standard JSON, so NaN and Infinity never enter a log (I03).
Test seams: HARNESS_NOW (an ISO time used as now), HARNESS_SWAP_USED_MB ("none" = unread).
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from harnesslib import result as r
from harnesslib import strictjson
from harnesslib import validate as v
from harnesslib.repo import find_root, run_git

IDENTITY_PATH = os.path.join("~", ".config", "harness", "identity.json")
SESSION_ENV = ("HARNESS_SESSION_ID", "CLAUDE_CODE_SESSION_ID")
LOG_DIR = os.path.join(".harness", "log")
ACTOR_RE = re.compile(r"^[A-Za-z0-9-]+$")
SESSION_RE = re.compile(r"^[0-9a-f]{8}")
USAGE_RE = re.compile(r"^(?:([^/:=\s]+)(?:/([^/:=\s]+))?:)?([A-Za-z0-9_-]+)=([^@\s]+)(?:@(\S+))?$")
BALANCE_RE = re.compile(r"^([a-z0-9]+(?:-[a-z0-9]+)*)=(\S+)$")
HHMM_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
COMMON = ("schema_version", "record_type", "ts", "session_id", "actor", "machine", "project")
USAGE_SOURCES = ("completion_report", "sdk_result", "cli_stream", "api_response", "reported_by_user", "unavailable")
USAGE_FIELDS = ("input_tokens", "cached_input_tokens", "cache_creation_tokens", "output_tokens",
                "reasoning_tokens", "total_tokens", "tool_uses", "duration_ms")


class BuildError(Exception):
    """The record could not be built: ERROR (exit 3), nothing written."""


class Rejected(Exception):
    """The record is wrong: FAIL (exit 1), nothing written."""

    def __init__(self, text: str, detail: Optional[List[str]] = None):
        super().__init__(text)
        self.detail = detail or []


def now() -> datetime:
    fixed = os.environ.get("HARNESS_NOW")
    if fixed:
        try:
            return datetime.fromisoformat(fixed)
        except ValueError:
            raise BuildError(f"HARNESS_NOW {fixed!r} is not an ISO time")
    return datetime.now().astimezone()


def swap_used_mb() -> Optional[float]:
    forced = os.environ.get("HARNESS_SWAP_USED_MB")
    if forced is not None:
        return None if forced == "none" else float(forced)
    if sys.platform != "darwin":
        return None
    try:
        out = subprocess.run(["sysctl", "-n", "vm.swapusage"], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, timeout=2).stdout.decode()
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"used = ([\d.]+)M", out)
    return float(m.group(1)) if m else None


def number(text: str) -> float:
    n = float(text)
    if not math.isfinite(n):
        raise ValueError(text)
    return int(n) if n.is_integer() else n


def load_identity() -> Dict[str, Any]:
    path = os.path.expanduser(os.environ.get("HARNESS_IDENTITY") or IDENTITY_PATH)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return {"_missing": path}
    except (OSError, ValueError) as exc:
        raise BuildError(f"identity file {path} is unreadable: {exc}")
    if not isinstance(data, dict):
        raise BuildError(f"identity file {path} is not a JSON object")
    data["_path"] = path
    return data


class Session:
    """Where a record goes and the common fields it carries."""

    def __init__(self, args: argparse.Namespace, given: Dict[str, Any]):
        self.identity = load_identity()
        self.root = self.find_checkout(args.root)
        self.actor = given.get("actor") or args.actor or self.from_identity("actor", "--actor")
        self.machine = given.get("machine") or args.machine or self.from_identity("machine", "--machine")
        if not isinstance(self.actor, str) or not ACTOR_RE.match(self.actor):
            raise BuildError(f"actor {self.actor!r} must be letters, digits and hyphens (it names the log file)")
        self.session_id = given.get("session_id") or args.session_id or next(
            (os.environ[k] for k in SESSION_ENV if os.environ.get(k)), None)
        if not self.session_id:
            raise BuildError("no session id: pass --session-id, or set HARNESS_SESSION_ID "
                             "(Claude Code sets CLAUDE_CODE_SESSION_ID)")
        if not isinstance(self.session_id, str) or not SESSION_RE.match(self.session_id):
            raise BuildError(f"session id {self.session_id!r} must start with 8 lowercase hex characters")
        self.now = now()
        self.project = given.get("project") or self.project_name()
        self.path = self.log_path()

    def from_identity(self, key: str, flag: str) -> str:
        if "_missing" in self.identity:
            raise BuildError(f"no identity file at {self.identity['_missing']}; create it with "
                             f'{{"actor": "...", "machine": "..."}}, or pass {flag}')
        value = self.identity.get(key)
        if not isinstance(value, str) or not value:
            raise BuildError(f"identity file {self.identity['_path']} has no '{key}'; add it, or pass {flag}")
        return value

    @staticmethod
    def find_checkout(root: Optional[str]) -> str:
        start = root or os.getcwd()
        if not os.path.isdir(start):
            raise BuildError(f"--root {start} is not a directory")
        top = find_root(start)
        if top is None:
            raise BuildError(f"{start} is not in a git checkout; pass --root (the checkout the session started in)")
        from harnesslib.config import committed_link
        linked = committed_link(os.path.join(top, ".harness", "project.json"))
        if linked:  # D105, LF-5: read here without the loader, so the loader's rule is applied here
            raise BuildError(f"{linked} is a link; .harness/project.json is a file in its repository, not a link, "
                             "so that a commit shows the settings that run [layer-link]")
        if not os.path.isfile(os.path.join(top, ".harness", "project.json")):
            raise BuildError(f"{top} has not opted in to the harness (no .harness/project.json)")
        _, git_dir = run_git(top, "rev-parse", "--absolute-git-dir")
        _, common = run_git(top, "rev-parse", "--git-common-dir")
        common_dir = os.path.normpath(os.path.join(top, common.decode().strip()))
        if git_dir and os.path.realpath(git_dir.decode().strip()) != os.path.realpath(common_dir):
            raise BuildError(f"{top} is a linked worktree; logs are written in the checkout the session "
                             "started in, never in a lane's worktree (D18); pass --root")
        return top

    def project_name(self) -> str:
        try:
            with open(os.path.join(self.root, ".harness", "project.json"), encoding="utf-8") as fh:
                name = json.load(fh).get("project")
        except (OSError, ValueError, AttributeError):
            name = None
        return name if isinstance(name, str) and name else os.path.basename(self.root)

    def log_path(self) -> str:
        folder = os.path.join(self.root, LOG_DIR)
        found = sorted(glob.glob(os.path.join(folder, f"*_{self.actor}_{self.session_id[:8]}.jsonl")))
        if len(found) > 1:
            raise BuildError(f"{len(found)} log files for session {self.session_id[:8]}: "
                             + ", ".join(os.path.basename(f) for f in found))
        if found:
            return found[0]
        return os.path.join(folder, f"{self.now.date().isoformat()}_{self.actor}_{self.session_id[:8]}.jsonl")

    def common(self, record_type: str, ts: Optional[str]) -> Dict[str, Any]:
        return {"schema_version": 1, "record_type": record_type,
                "ts": ts or self.now.isoformat(timespec="seconds"), "session_id": self.session_id,
                "actor": self.actor, "machine": self.machine, "project": self.project}


def registry_of(root: str) -> Dict[str, Any]:
    """The registry in effect, or {} when it cannot be read (the identity file's plan is the fallback)."""
    from harnesslib import registry

    try:
        return registry.load(root)[0]
    except registry.LoadError:
        return {}


def default_provider(reg: Dict[str, Any], model: Optional[str], legacy: Dict[str, Any]) -> Optional[str]:
    from harnesslib import registry

    provider = registry.provider_of_model(reg, model)
    if provider:
        return provider
    found = registry.providers_of_model(reg, model)
    if len(found) > 1:  # D82: the pool is set by how the engine is signed in, never guessed
        raise BuildError(f"model {model} is on more than one provider ({', '.join(found)}), so the pool cannot "
                         f"be told from the model; name it, e.g. --usage {found[0]}:weekly=31 (D82)")
    return legacy.get("provider")


def moment(text: str, at: datetime, what: str) -> datetime:
    """HH:MM as the next such time after `at` (in at's zone), or an ISO time with an offset, after `at`."""
    m = HHMM_RE.match(text)
    if m:
        t = at.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0)
        return t if t > at else t + timedelta(days=1)
    try:
        t = datetime.fromisoformat(text)
    except ValueError:
        raise BuildError(f"{what} {text!r}: expected HH:MM or an ISO time with an offset")
    if t.tzinfo is None:
        raise BuildError(f"{what} {text!r}: an ISO time needs its offset, e.g. 2026-10-26T16:06:00-07:00")
    if t <= at:
        raise BuildError(f"{what} {text!r} is not after {at.isoformat(timespec='seconds')}")
    return t


def plan_usage(specs: List[str], source: str, identity: Dict[str, Any], root: str,
               model: Optional[str], at: datetime) -> List[Dict[str, Any]]:
    out = []
    reg: Optional[Dict[str, Any]] = None
    legacy = identity.get("plan") if isinstance(identity.get("plan"), dict) else {}
    for spec in specs:
        m = USAGE_RE.match(spec)
        if not m:
            raise BuildError(f"--usage {spec!r}: expected [provider[/plan]:]window=pct[@reset], e.g. weekly=33 "
                             "or session=40@16:06")
        provider, plan, window, raw, resets = m.groups()
        if plan is None:
            reg = registry_of(root) if reg is None else reg
            if provider is None:
                provider = default_provider(reg, model, legacy)
                if provider is None:
                    raise BuildError(f"--usage {spec!r} names no provider, and model {model!r} is not in the "
                                     "registry; write it as <provider>:" + spec)
            entry = (reg.get("providers") or {}).get(provider)
            plan = entry.get("plan") if isinstance(entry, dict) else None
            if not plan and legacy.get("provider") == provider:
                plan = legacy.get("plan")
            if not isinstance(plan, str) or not plan:
                raise BuildError(f"--usage {spec!r}: no plan name for provider {provider}; set providers.{provider}"
                                 ".plan in your personal registry layer (~/.config/harness/registry.json), or write "
                                 f"{provider}/<plan>:{spec.split(':')[-1]}")
        if raw == "unknown":
            pct, src = None, "unavailable"
        else:
            try:
                pct, src = number(raw), source
            except ValueError:
                raise BuildError(f"--usage {spec!r}: pct must be a number or 'unknown'")
        item = {"provider": provider, "plan": plan, "window": window, "pct": pct, "source": src}
        if resets:
            t = moment(resets, at, f"--usage {spec!r}: reset")
            reg = registry_of(root) if reg is None else reg
            w = rolling_window(reg, provider, window)
            if w and (t - at).total_seconds() > w["hours"] * 3600:
                raise BuildError(f"--usage {spec!r}: the reset is {(t - at).total_seconds() / 3600:.1f} h away, and "
                                 f"{provider}'s {window} window rolls over {w['hours']:g} h; check the time on the meter")
            item["resets_at"] = t.isoformat(timespec="seconds")
        out.append(item)
    return out


def rolling_window(reg: Dict[str, Any], provider: str, window: str) -> Optional[Dict[str, Any]]:
    from harnesslib import registry

    entry = (reg.get("providers") or {}).get(provider)
    w = registry.windows(entry).get(window) if isinstance(entry, dict) else None
    return w if w and w.get("kind") == "rolling" and registry.is_number(w.get("hours")) else None


def balances(specs: List[str], source: str, root: str) -> List[Dict[str, Any]]:
    out = []
    providers = registry_of(root).get("providers") or {}
    for spec in specs:
        m = BALANCE_RE.match(spec)
        if not m:
            raise BuildError(f"--balance {spec!r}: expected provider=usd, e.g. openrouter=4.05")
        provider, raw = m.groups()
        entry = providers.get(provider)
        if not isinstance(entry, dict) or "balance" not in entry:
            raise BuildError(f"--balance {spec!r}: provider {provider} is not paced on a balance in the registry "
                             "(providers.<name>.balance, D66)")
        if raw == "unknown":
            out.append({"provider": provider, "usd": None, "source": "unavailable"})
            continue
        try:
            usd = number(raw)
        except ValueError:
            raise BuildError(f"--balance {spec!r}: usd must be a number or 'unknown'")
        out.append({"provider": provider, "usd": usd, "source": source})
    return out


def key_readings(providers: List[str], root: str) -> List[Dict[str, Any]]:
    """The harness key's own figures, read from the provider (D69); never the account balance."""
    from harnesslib import openrouter

    entries = registry_of(root).get("providers") or {}
    out = []
    for provider in providers:
        entry = entries.get(provider)
        if not isinstance(entry, dict) or not isinstance(entry.get("key"), dict):
            raise BuildError(f"--key {provider}: no key for provider {provider} in the registry "
                             "(providers.<name>.key, D68), or the registry cannot be read")
        try:
            out.append(openrouter.fetch(provider, entry["key"]))
        except openrouter.Unavailable as exc:
            raise BuildError(f"--key {provider}: {exc}")
    return out


def session_model(existing: List[Dict[str, Any]]) -> Optional[str]:
    start = next((rec for rec in existing if rec.get("record_type") == "session_start"), None)
    model = start.get("model") if start else None
    return model if isinstance(model, str) else None


def finish(record: Dict[str, Any], args: argparse.Namespace) -> Dict[str, Any]:
    if args.notes:
        record["notes"] = args.notes
    return record


def build_start(s: Session, args: argparse.Namespace, existing: List[Dict[str, Any]]) -> Dict[str, Any]:
    orchestrator = args.orchestrator or ("claude-code" if os.environ.get("CLAUDECODE") == "1" else None)
    if orchestrator is None:
        raise BuildError("pass --orchestrator (human, script, claude-code, codex, antigravity-cli, gemini-cli)")
    effort = args.effort or (os.environ.get("CLAUDE_EFFORT") if orchestrator == "claude-code" else None)
    rec = s.common("session_start", args.ts)
    rec.update({"orchestrator": orchestrator, "model": args.model, "effort": effort or None,
                "plan_usage": plan_usage(args.usage, args.usage_source, s.identity, s.root, args.model, s.now),
                "goal": args.goal})
    if args.balance:
        rec["balances"] = balances(args.balance, args.usage_source, s.root)
    swap = swap_used_mb()
    if swap is not None:
        rec["swap_used_mb"] = swap
    if args.concurrent:
        rec["concurrent_activity"] = args.concurrent
    return finish(rec, args)


def build_end(s: Session, args: argparse.Namespace, existing: List[Dict[str, Any]]) -> Dict[str, Any]:
    rec = s.common("session_end", args.ts)
    rec.update({"plan_usage": plan_usage(args.usage, args.usage_source, s.identity, s.root,
                                         session_model(existing), s.now),
                "deliverables": args.deliverable, "concurrent_activity": args.concurrent,
                "abrupt": args.abrupt})
    if args.balance:
        rec["balances"] = balances(args.balance, args.usage_source, s.root)
    swap = None if args.abrupt else swap_used_mb()  # a later session's swap is not this session's
    if swap is not None:
        rec["swap_used_mb"] = swap
    return finish(rec, args)


def build_reading(s: Session, args: argparse.Namespace, existing: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not args.usage and not args.balance and not args.key:
        raise BuildError("a reading needs at least one --usage, --balance or --key")
    rec = s.common("usage_reading", args.ts)
    rec.update({"plan_usage": plan_usage(args.usage, args.usage_source, s.identity, s.root,
                                         session_model(existing), s.now),
                "balances": balances(args.balance, args.usage_source, s.root)})
    if args.key:
        rec["keys"] = key_readings(args.key, s.root)
    return finish(rec, args)


def all_records(root: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for path in sorted(glob.glob(os.path.join(root, LOG_DIR, "*.jsonl"))):
        with open(path, "rb") as fh:
            out.extend(parse_lines(fh.read()))
    return out


def latest_reset_reported(records: List[Dict[str, Any]], actor: str, provider: str, window: str) -> Optional[datetime]:
    """The reset given with this person's latest reading of a window, if that reading gave one: another's plan resets
    at its own time."""
    from harnesslib.scoreboard import held, parse_ts

    latest: Optional[Tuple[datetime, Optional[str]]] = None
    for rec in records:
        at = parse_ts(rec.get("ts"))
        for u in held(rec, "plan_usage"):
            if at and rec.get("actor") == actor and u.get("provider") == provider and u.get("window") == window \
                    and (latest is None or at >= latest[0]):
                latest = (at, u.get("resets_at"))
    try:
        return datetime.fromisoformat(latest[1]) if latest and latest[1] else None
    except ValueError:
        return None


def build_override(s: Session, args: argparse.Namespace, existing: List[Dict[str, Any]]) -> Dict[str, Any]:
    """D65: lifts one window's pace line or stop until that window next resets, never longer."""
    from harnesslib import registry

    provider = (registry_of(s.root).get("providers") or {}).get(args.provider)
    if not isinstance(provider, dict):
        raise Rejected(f"no-window: no provider {args.provider!r} in the registry")
    wins = registry.windows(provider)
    if args.window not in wins:
        why = (" (a balance stop is not overridden: add funds or lower the reserve, D66)"
               if "balance" in provider else "")
        raise Rejected(f"no-window: provider {args.provider} has no pace window {args.window!r}"
                       f"{'; it has ' + ', '.join(sorted(wins)) if wins else ''}{why}")
    w = wins[args.window]
    if w.get("kind") == "rolling":
        reset = latest_reset_reported(all_records(s.root) + existing, s.actor, args.provider, args.window)
        reset = reset if reset and reset > s.now else None
        limit = s.now + timedelta(hours=w["hours"]) if registry.is_number(w.get("hours")) else None
        source = "the reset reported with its latest reading"
    else:
        reset = registry.next_reset(w, s.now)
        limit = s.now + timedelta(days=7 if w.get("kind") == "weekly" else 1)
        source = f"its {w.get('kind')} reset in the registry"
    until = moment(args.until, s.now, "--until") if args.until else None
    if until is None and reset is None:
        raise Rejected(f"reset-unknown: when {args.provider}:{args.window} next resets is unknown; "
                       + ("give it with a reading (--usage " + args.window + "=<pct>@HH:MM) or "
                          if w.get("kind") == "rolling" else "set its reset in the registry, or ")
                       + "pass --until HH:MM")
    cap = reset or limit
    if until is not None and cap is not None and until > cap:
        raise Rejected(f"override-too-long: --until {until.isoformat(timespec='minutes')} is after the window's "
                       f"next reset, {cap.isoformat(timespec='minutes')} ({source if reset else 'its hours from now'}); "
                       "an override lasts one window, never longer (D65)")
    rec = s.common("override", args.ts)
    rec.update({"provider": args.provider, "window": args.window, "reason": args.reason,
                "expires_at": (until or reset).isoformat(timespec="seconds")})  # type: ignore[union-attr]
    return finish(rec, args)


def read_gate_json(path: str) -> Dict[str, Any]:
    try:
        text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
        data = strictjson.loads(text)
    except (OSError, ValueError) as exc:
        raise BuildError(f"--gate-json {path}: cannot read the gate result: {exc}")
    if not isinstance(data, dict) or "verdict" not in data:
        raise BuildError(f"--gate-json {path}: not the output of `harness gate --json` (no 'verdict')")
    return data


CYCLE_PERIODS = (2, 3)  # A,B,A,B and A,B,C,A,B,C; longer cycles do not fit in 8 attempts twice
SAME_ERROR_KILL = 3
MAX_ATTEMPTS = 8


def sig_of(gate: Dict[str, Any]) -> str:
    return gate.get("signature") or r.signature(gate.get("name"), gate.get("verdict"), gate.get("reason"))


def repeat_state(existing: List[Dict[str, Any]], task_id: str, attempt: int, gate: Dict[str, Any]) -> Dict[str, Any]:
    """How this attempt's failure relates to the task's earlier attempts in this session (D39, D40).

    Only FAIL can repeat: an ERROR did not judge the work (D15), so ERROR attempts are skipped.
      same_error_as_previous  this FAIL has the signature of the latest earlier attempt; None if none
      same_error_count        FAILs with this signature so far, this one included; None unless FAIL
      error_cycle             the period p when the last 2p FAILs repeat with period p (A,B,A,B is 2)"""
    earlier = sorted((x for x in existing if x.get("record_type") == "attempt" and x.get("task_id") == task_id
                      and isinstance(x.get("attempt"), int) and x["attempt"] < attempt),
                     key=lambda x: (x["attempt"], str(x.get("ts"))))
    state: Dict[str, Any] = {"same_error_as_previous": None, "same_error_count": None, "error_cycle": None}
    if earlier:
        prev = earlier[-1].get("gate") or {}
        state["same_error_as_previous"] = (gate["verdict"] == "FAIL" and prev.get("verdict") == "FAIL"
                                           and sig_of(prev) == gate["signature"])
    if gate["verdict"] != "FAIL":
        return state
    fails = [sig_of(x.get("gate") or {}) for x in earlier if (x.get("gate") or {}).get("verdict") == "FAIL"]
    fails.append(gate["signature"])
    state["same_error_count"] = fails.count(gate["signature"])
    for p in CYCLE_PERIODS:
        tail = fails[-2 * p:]
        if len(tail) == 2 * p and tail[:p] == tail[p:] and len(set(tail[:p])) == p:
            state["error_cycle"] = p
            break
    return state


def kill_due(attempt: int, gate: Dict[str, Any], state: Dict[str, Any]) -> Optional[str]:
    """The kill rule this FAIL triggers, if any (G2: 3 times the same error, a cycle, or attempt 8)."""
    if gate["verdict"] != "FAIL":
        return None
    if (state["same_error_count"] or 0) >= SAME_ERROR_KILL:
        return "same_error_3"
    if state["error_cycle"]:
        return "error_cycle"
    if attempt >= MAX_ATTEMPTS:
        return "max_attempts"
    return None


def build_attempt(s: Session, args: argparse.Namespace, existing: List[Dict[str, Any]]) -> Dict[str, Any]:
    g = read_gate_json(args.gate_json)
    task_id = args.task_id or g.get("task_id")
    if not task_id:
        raise BuildError("no task id: the gate result has none; pass --task-id")
    gate = {"verdict": g.get("verdict"), "reason": g.get("reason"), "duration_ms": g.get("duration_ms")}
    if g.get("gate"):
        gate["name"] = g["gate"]
    gate["signature"] = r.signature(gate.get("name"), gate["verdict"], gate["reason"])  # recomputed, never trusted
    usage: Dict[str, Any] = {"source": args.usage_source}
    usage.update({k: None for k in USAGE_FIELDS})
    usage.update({k: getattr(args, k) for k in ("total_tokens", "tool_uses", "duration_ms")
                  if getattr(args, k) is not None})
    cost = {"basis": args.cost_basis, "cost_equiv_usd": args.cost_equiv_usd, "spend_usd": args.spend_usd}
    pool = attempt_pool(s, args, existing, task_id)
    if pool:
        cost["provider"] = pool
    state = repeat_state(existing, task_id, args.attempt, gate)
    due = kill_due(args.attempt, gate, state)
    if due and args.outcome == "retry" and not args.coached:
        raise Rejected(f"kill-rule-due: {due} ({state_text(state, args.attempt)}); log --outcome kill, "
                       "escalate or abandon, or --coached to record that you kept going past it")
    if args.coached and not due:
        raise Rejected("coached-without-kill-rule: --coached records going past a kill rule, and none is due")
    rec = s.common("attempt", args.ts)
    rec.update({"task_id": task_id, "attempt": args.attempt, "engine": args.engine,
                "model_reported": args.model_reported, "usage": usage, "cost": cost, "gate": gate,
                "outcome": args.outcome, "kill_rule": args.kill_rule or due})
    rec.update(state)
    if args.same_error:  # the orchestrator's own view, kept beside the computed one (D39)
        rec["same_error_stated"] = args.same_error == "yes"
    rec["coached_instead_of_killed"] = args.coached
    return finish(rec, args)


def attempt_pool(s: Session, args: argparse.Namespace, existing: List[Dict[str, Any]], task_id: str) -> Optional[str]:
    """The provider a metered attempt billed, written with it so that no later record can move the money: --provider,
    else what this session's task record names, else the one provider that holds the model (D82). When that is a plan
    which spills at its limit, metered money is the pool's it spills to (D83). One that cannot be
    told, or that the registry does not have, is refused. Without a readable registry nothing can be checked."""
    from harnesslib import registry

    reg = registry_of(s.root)
    providers = reg.get("providers") or {}

    def charged(name: str, said_by: str) -> str:
        if reg and name not in providers:
            raise BuildError(f"{said_by} names provider {name}, which the registry does not have; "
                             "name the pool this metered attempt billed with --provider")
        return registry.metered_pool(providers.get(name), name)

    if args.provider:
        if args.provider not in (reg.get("providers") or {}):
            raise BuildError(f"--provider {args.provider}: no such provider in the registry")
        return args.provider
    if args.cost_basis != "metered" and args.spend_usd is None:
        return None
    task = next((x for x in reversed(existing) if x.get("record_type") == "task" and x.get("task_id") == task_id), {})
    routing = task.get("routing") or {}
    if isinstance(routing.get("provider"), str):
        return charged(routing["provider"], "the task record")
    model = routing.get("model_id") or args.model_reported
    found = registry.providers_of_model(reg, model)
    if len(found) > 1:
        raise BuildError(f"model {model} is on more than one provider ({', '.join(found)}), so the pool this "
                         f"metered attempt billed cannot be told from the model; name it, e.g. --provider {found[0]} (D82)")
    if reg and not found:
        raise BuildError("no provider can be told for this metered attempt: the task record names none and "
                         + (f"the registry does not have model {model}" if model else "no model was given")
                         + "; name the pool it billed with --provider")
    return charged(found[0], f"the registry's entry for {model}") if found else None


def state_text(state: Dict[str, Any], attempt: int) -> str:
    if state["error_cycle"]:
        return f"the last {2 * state['error_cycle']} failures repeat with period {state['error_cycle']}"
    if (state["same_error_count"] or 0) >= SAME_ERROR_KILL:
        return f"the same error {state['same_error_count']} times"
    return f"attempt {attempt} of {MAX_ATTEMPTS}"


def read_record_arg(path: Optional[str]) -> Dict[str, Any]:
    try:
        text = open(path, encoding="utf-8").read() if path else sys.stdin.read()
        data = strictjson.loads(text)
    except (OSError, ValueError) as exc:
        raise BuildError(f"cannot read the record: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("record_type"), str):
        raise BuildError("the record must be a JSON object with a 'record_type'")
    return data


def build_append(s: Session, args: argparse.Namespace, existing: List[Dict[str, Any]]) -> Dict[str, Any]:
    given = args.given
    rec = s.common(given["record_type"], given.get("ts") or args.ts)
    rec.update({k: val for k, val in given.items() if k not in COMMON})
    return finish(rec, args)


def order_problem(record: Dict[str, Any], existing: List[Dict[str, Any]]) -> Optional[str]:
    kinds = [x.get("record_type") for x in existing]
    kind = record["record_type"]
    if kind == "session_start":
        return "session-order: this session's log already has records; session_start comes first, once" if kinds else None
    if "session_start" not in kinds:
        return f"session-order: no session_start for session {record['session_id'][:8]}; run `harness log start` first"
    if "session_end" in kinds:
        return "session-order: the session already has a session_end; nothing is appended after it"
    return None


def check_record(record: Dict[str, Any], basename: str) -> List[str]:
    """Validate the one record under its file's name; returns warning lines, raises Rejected."""
    tmp = tempfile.mkdtemp(prefix="harness-log-")
    try:
        path = os.path.join(tmp, basename)
        try:
            text = strictjson.dumps(record)
        except ValueError as exc:
            raise Rejected(f"the record holds a number that is not finite ({exc}); nothing written")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        code, lines, result = v.validate([path], "evidence-log", discover_root=False, shared=False)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if code == r.FAIL:
        raise Rejected(result.split(": ", 1)[1], lines)
    if code != r.PASS:
        raise BuildError(result)
    return lines


def lock(fh: Any) -> None:
    if os.name == "posix":
        import fcntl
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)


def write(s: Session, args: argparse.Namespace, builder: Any) -> Tuple[int, List[str], str]:
    """Build, check and append under an exclusive lock, so parallel writers keep the order."""
    rel = os.path.relpath(s.path, s.root)
    if args.dry_run:
        existing = []
        if os.path.exists(s.path):
            with open(s.path, "rb") as fh:
                existing = parse_existing(fh.read(), rel)
        record = builder(s, args, existing)
        problem = order_problem(record, existing)
        if problem:
            raise Rejected(problem)
        warnings = check_record(record, os.path.basename(s.path))
        return r.PASS, warnings + [strictjson.dumps(record)], f"PASS log: dry run, {record['record_type']} for {rel} not written"
    os.makedirs(os.path.dirname(s.path), exist_ok=True)
    with open(s.path, "ab+") as fh:
        lock(fh)
        fh.seek(0)
        data = fh.read()
        try:
            existing = parse_existing(data, rel)
            record = builder(s, args, existing)
            problem = order_problem(record, existing)
            if problem:
                raise Rejected(problem)
            warnings = check_record(record, os.path.basename(s.path))
        except (Rejected, BuildError):
            if not data:  # opening created the file; nothing written means no file either
                os.remove(s.path)
            raise
        lead = b"\n" if data and not data.endswith(b"\n") else b""
        fh.write(lead + strictjson.dumps(record).encode("utf-8") + b"\n")
    return r.PASS, warnings, f"PASS log: appended {record['record_type']} to {rel} (record {len(existing) + 1})"


def parse_lines(data: bytes) -> List[Dict[str, Any]]:
    """Every record in a log, for reading across logs; a damaged line is left out here, and
    `harness validate` (run by the scoreboard) is what reports it."""
    out = []
    for line in data.decode("utf-8", "replace").splitlines():
        try:
            rec = strictjson.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict):
            out.append(rec)
    return out


def parse_existing(data: bytes, rel: str) -> List[Dict[str, Any]]:
    """The records of the log about to be appended to. A damaged line stops the append (I04,
    RV): ordering and kill counts read these records, so one skipped in silence could let a
    session_start in twice or reset an attempt count. The line's text is never echoed."""
    out = []
    for n, raw in enumerate(data.split(b"\n"), 1):
        if not raw.strip():
            continue
        try:
            rec = strictjson.loads(raw.decode("utf-8"))
        except UnicodeDecodeError:
            problem = "is not UTF-8"
        except ValueError:
            problem = "is not valid JSON"
        else:
            if isinstance(rec, dict):
                out.append(rec)
                continue
            problem = "is not a JSON object"
        raise BuildError(f"{rel} line {n} {problem}; the log is damaged, so nothing is appended to it. "
                         "Repair or move that line by hand (git shows what it was), then run the command again")
    return out


def parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", help="the checkout the session started in (default: the one holding the current directory)")
    common.add_argument("--session-id", help="default: HARNESS_SESSION_ID, else CLAUDE_CODE_SESSION_ID")
    common.add_argument("--actor", help="default: the identity file")
    common.add_argument("--machine", help="default: the identity file")
    common.add_argument("--ts", help="ISO 8601 time with offset, when the record describes an earlier moment")
    common.add_argument("--notes", help="free text for people; never parsed")
    common.add_argument("--dry-run", action="store_true", help="check and print the record; write nothing")
    usage_args = argparse.ArgumentParser(add_help=False)
    usage_args.add_argument("--usage", action="append", required=True, metavar="[PROVIDER/PLAN:]WINDOW=PCT[@RESET]",
                            help="a plan-usage reading, e.g. weekly=33, session=40@16:06 or session=unknown; "
                                 "repeat per window")
    usage_args.add_argument("--balance", action="append", default=[], metavar="PROVIDER=USD",
                            help="a prepaid balance, e.g. openrouter=4.05 (D66); repeat per provider")
    usage_args.add_argument("--usage-source", default="reported_by_user", choices=USAGE_SOURCES)

    ap = argparse.ArgumentParser(prog="harness log", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="kind")
    p = sub.add_parser("start", parents=[common, usage_args], help="session_start")
    p.add_argument("--model", required=True, help="the exact model id, e.g. claude-opus-5-5")
    p.add_argument("--goal", required=True)
    p.add_argument("--effort", help="default: CLAUDE_EFFORT under Claude Code, else null")
    p.add_argument("--orchestrator", choices=("human", "script", "claude-code", "codex", "antigravity-cli", "gemini-cli"),
                   help="default: claude-code when CLAUDECODE=1")
    p.add_argument("--concurrent", help="other work on the account or machine")
    p = sub.add_parser("end", parents=[common, usage_args], help="session_end")
    p.add_argument("--deliverable", action="append", default=[], help="a path; repeat")
    p.add_argument("--concurrent", required=True, help="other work on the account or machine, or 'none known'")
    p.add_argument("--abrupt", action="store_true", help="written afterwards by a later session")
    p = sub.add_parser("reading", parents=[common], help="usage_reading, mid-session")
    p.add_argument("--usage", action="append", default=[], metavar="[PROVIDER/PLAN:]WINDOW=PCT[@RESET]")
    p.add_argument("--balance", action="append", default=[], metavar="PROVIDER=USD")
    p.add_argument("--key", action="append", default=[], metavar="PROVIDER",
                   help="read the harness key's cap, use and expiry from the provider, e.g. openrouter (D69)")
    p.add_argument("--usage-source", default="reported_by_user", choices=USAGE_SOURCES)
    p = sub.add_parser("override", parents=[common], help="override, on the person's word only (D65)")
    p.add_argument("--provider", required=True)
    p.add_argument("--window", required=True, help="a pace window in the registry, e.g. session or weekly")
    p.add_argument("--reason", required=True, help="the person's reason, as they gave it")
    p.add_argument("--until", help="HH:MM or an ISO time: an earlier end, or the end when the reset is unknown")
    p = sub.add_parser("attempt", parents=[common], help="attempt, from `harness gate --json`")
    p.add_argument("--gate-json", required=True, help="the gate result file, or - for stdin")
    p.add_argument("--task-id", help="default: the gate result's task_id")
    p.add_argument("--attempt", type=int, required=True)
    p.add_argument("--engine", required=True, help="what ran the worker, e.g. claude-code-agent")
    p.add_argument("--model-reported", help="the model the worker reported running as")
    p.add_argument("--outcome", required=True, choices=("pass", "retry", "escalate", "kill", "abandon"))
    p.add_argument("--kill-rule", choices=("max_attempts", "same_error_3", "error_cycle"),
                   help="default: the rule that is due, computed from this task's attempts in the session")
    p.add_argument("--same-error", choices=("yes", "no"),
                   help="the orchestrator's view, recorded as same_error_stated; same_error_as_previous "
                        "is always computed from the gate's error signature (D39)")
    p.add_argument("--coached", action="store_true", help="the orchestrator kept going past a kill rule")
    p.add_argument("--usage-source", default="unavailable", choices=USAGE_SOURCES)
    p.add_argument("--total-tokens", type=int)
    p.add_argument("--tool-uses", type=int)
    p.add_argument("--duration-ms", type=int, help="the worker's duration (the gate's is in the gate result)")
    p.add_argument("--cost-basis", default="unavailable", choices=("plan", "metered", "unavailable"))
    p.add_argument("--cost-equiv-usd", type=float)
    p.add_argument("--spend-usd", type=float)
    p.add_argument("--provider", help="the pool this attempt billed (cost.provider); needed for metered spend on a "
                   "model held by more than one provider (D82)")
    p = sub.add_parser("append", parents=[common], help="any record type, as JSON")
    p.add_argument("--record", help="a file holding one JSON object (default: stdin)")
    return ap


BUILDERS = {"start": build_start, "end": build_end, "reading": build_reading, "override": build_override,
            "attempt": build_attempt, "append": build_append}


def main(argv: List[str]) -> int:
    ap = parser()
    args = ap.parse_args(argv)
    if not args.kind:
        ap.print_usage(sys.stderr)
        return r.ERROR
    try:
        args.given = read_record_arg(args.record) if args.kind == "append" else {}
        session = Session(args, args.given)
        code, lines, result = write(session, args, BUILDERS[args.kind])
    except Rejected as exc:
        code, lines, result = r.FAIL, exc.detail, f"FAIL log: nothing written: {exc}"
    except BuildError as exc:
        code, lines, result = r.ERROR, [], f"ERROR log: nothing written: {exc}"
    stream = sys.stdout if code == r.PASS else sys.stderr
    for line in lines[-r.MAX_DETAIL:]:
        print(line, file=stream)
    print(r.clip_ids(result), file=stream)
    return code
