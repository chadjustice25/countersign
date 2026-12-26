"""`harness scoreboard [--json]`: what the evidence logs say, each number with its sample size.

Reads every <root>/.harness/log/*.jsonl (root: --root, else the git checkout holding the
current directory) and validates them with the evidence-log rule set first. Unknown is
shown as unknown, never as 0. Sections:
  sessions     one row per session (a person's session ID): model, effort, plan-usage readings at start and end and
               their change; a session with no session_end is "open" ("current" when it is
               the session running the command), and a later session should close it (D18)
  pace         per provider window in the registry (D67), the latest reading: a weekly or
               daily window with slack_pct against its line, 100 x time since reset / period
               + slack (D19); any window with stop_pct stops new fan-out at or over it; a
               rolling window's reading is stale once the reset given with it has passed.
               An active override (D65) marks the line "overridden by"; overrides are
               counted over 7 days. A provider paced on a balance (D66) shows the latest
               balance less the harness's own reported spend on it since (an upper bound:
               other users of the account are not seen), stopped at or below reserve_usd,
               unknown once older than max_age_days. A provider with a key in the registry
               (D68) gets a <provider>:key line from its latest key reading (D69): what is
               left of the key's cap and its reset, its use today, and days to its expiry
               (a warning within expiry_warn_days; past it, a stop). The key's figures never
               feed the balance. A provider without windows, a balance or a key gets no line.
               When the logs are more than one person's, each person gets their own lines,
               `<provider>:<window> (<actor>)`, and a balance they gave no reading of is unknown:
               one person's reading or override never stands for another's. The log does not say
               whether two people share an account, so spend counts against every person's balance.
               Spend is a provider's by what the log held when it was written (never by a later
               record); where that does not settle it, the balance is unknown. Readings count only
               in the record types whose rules check them
  first_try    first-try pass rate per (model, effort, task type), one sample per task per
               model and effort (D90): a task's attempts are grouped by task ID, model and
               effort, and the first judged attempt (PASS or FAIL; an ERROR did not judge the
               work, D15) in each group is its sample. An attempt's model and effort come from
               the task record its own session wrote (routing model_id, else spawn alias),
               else its model_reported with effort unknown, so a later run never re-credits
               an earlier one. An unknown effort is its own value
  gates        verdict counts over all attempts, and the ERROR rate (infrastructure health)
  kills        kill-rule events, coached_instead_of_killed (kept going past a kill rule), and how
               often the orchestrator's stated same-error view disagreed with the signature (D39)
  null_fields  B2's kill criterion: a field null (or missing) in every record of its type in
               each of the last 3 sessions that wrote that type is a candidate to drop
Exit: 0 when every log file is valid; 1 when some are not (the board is still printed, from
the lines that parse); 3 when there are no logs.
"""
from __future__ import annotations

import glob
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from harnesslib import registry as reg
from harnesslib import result as r
from harnesslib import validate as v
from harnesslib.log import LOG_DIR, SESSION_ENV, now, parse_lines
from harnesslib.repo import find_root

NULL_RUN = 3  # B2 kill criterion
READINGS = {"plan_usage": ("session_start", "session_end", "usage_reading"),
            "balances": ("session_start", "session_end", "usage_reading"), "keys": ("usage_reading",)}
SKIP_FIELDS = {"schema_version", "record_type", "ts", "session_id", "actor", "machine", "project", "notes"}


def parse_ts(text: Any) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(text) if isinstance(text, str) else None
    except ValueError:
        return None


def usage_policy(root: str) -> Tuple[Dict[str, Dict[str, Any]], Optional[str]]:
    """Per provider: its pace windows and balance settings from the registry, and the models it
    bills (for spend); plus why, if unavailable."""
    try:
        merged, _ = reg.load(root)
    except reg.LoadError as exc:
        return {}, f"registry unavailable ({exc}); no pace lines"
    errors = [f for f in reg.check(merged) if f.severity == "error"]
    if errors:
        return {}, f"registry has {len(errors)} error(s) (run `harness registry`); no pace lines"
    out = {name: {"windows": reg.windows(p), "balance": p.get("balance"), "key": p.get("key"),
                  "at_limit": p.get("at_limit"), "billing": p.get("billing")}
           for name, p in merged["providers"].items()}
    out["_registry"] = {"models": merged.get("models") or {}}
    return out, None


def window_of(policy: Dict[str, Dict[str, Any]], provider: str, window: str) -> Optional[Dict[str, Any]]:
    return ((policy.get(provider) or {}).get("windows") or {}).get(window)


def last_reset(policy: Dict[str, Dict[str, Any]], provider: str, t: datetime,
               window: str = "weekly") -> Optional[datetime]:
    """The latest reset of a fixed window at or before t, or None if unknown."""
    w = window_of(policy, provider, window)
    return reg.last_reset(w, t) if w else None


def days_between(a: datetime, b: datetime) -> float:
    return (b.astimezone(timezone.utc) - a.astimezone(timezone.utc)).total_seconds() / 86400


def readings(rec: Dict[str, Any]) -> Dict[str, Optional[float]]:
    out = {}
    for u in held(rec, "plan_usage"):
        out[f"{u.get('provider')}/{u.get('plan')}:{u.get('window')}"] = u.get("pct")
    return out


def held(rec: Dict[str, Any], name: str) -> List[Dict[str, Any]]:
    """The readings of one kind in a record, from the record types whose rules check them and from no other: a field
    of that name elsewhere is kept by the log and was never checked, so it is no reading."""
    group = rec.get(name) if rec.get("record_type") in READINGS[name] else None
    return [x for x in group if isinstance(x, dict)] if isinstance(group, list) else []


def session_of(rec: Dict[str, Any]) -> Tuple[str, str]:
    """A session is one person's: two who carry the same ID have two sessions."""
    return str(rec.get("actor")), str(rec.get("session_id"))


def by_actor(rec: Dict[str, Any], actor: str) -> bool:
    return not actor or str(rec.get("actor")) == actor


def people(records: List[Dict[str, Any]]) -> List[str]:
    """Whose lines there are: each person in the logs, or [""] (no name shown) when there is one."""
    actors = sorted({str(rec.get("actor")) for rec in records})
    return actors if len(actors) > 1 else [""]


def in_time(rec: Dict[str, Any]) -> Tuple[datetime, str]:
    """For ordering records: by the moment, not by how it is written (two offsets sort wrongly as text)."""
    return parse_ts(rec.get("ts")) or datetime.max.replace(tzinfo=timezone.utc), str(rec.get("ts"))


def load(root: str) -> Tuple[List[str], List[Tuple[str, Dict[str, Any]]]]:
    files = sorted(glob.glob(os.path.join(root, LOG_DIR, "*.jsonl")))
    records = []
    for path in files:
        try:
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError:
            continue  # the validate step that runs first reports it as ERROR (I06)
        for rec in parse_lines(data):
            records.append((os.path.basename(path), rec))
    return files, records


def fixed_reset_passed(policy: Dict[str, Dict[str, Any]], provider: str, window: str,
                       t0: Optional[datetime], t1: Optional[datetime]) -> bool:
    if not (t0 and t1):
        return False
    a, b = last_reset(policy, provider, t0, window), last_reset(policy, provider, t1, window)
    return a is not None and a != b


def sessions(records: List[Dict[str, Any]], current: Optional[str],
             policy: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_id: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for rec in records:
        by_id.setdefault(session_of(rec), []).append(rec)
    rows = []
    for (_, sid), recs in by_id.items():
        start = next((x for x in recs if x.get("record_type") == "session_start"), None)
        end = next((x for x in recs if x.get("record_type") == "session_end"), None)
        first = start or min(recs, key=in_time)
        t0, t1 = parse_ts(first.get("ts")), parse_ts(end.get("ts")) if end else None
        before, after = readings(start) if start else {}, readings(end) if end else {}
        change: Dict[str, Any] = {}
        for key in sorted(set(before) | set(after)):
            a, b = before.get(key), after.get(key)
            provider = key.split("/")[0]
            if a is None or b is None:
                change[key] = {"delta": None, "why": "a reading is unknown or missing"}
            elif fixed_reset_passed(policy, provider, key.split(":", 1)[1], t0, t1):
                change[key] = {"delta": None, "why": f"a {key.split(':', 1)[1]} reset passed during the session"}
            elif b < a:
                change[key] = {"delta": None, "why": "the meter reset during the session"}
            else:
                fixed = (window_of(policy, provider, key.split(":", 1)[1]) or {}).get("kind") in ("weekly", "daily")
                change[key] = {"delta": round(b - a, 2), "why": None if fixed and t0 and t1
                               else "assumes one window; a reset in between would hide usage"}
        if end:
            status = "abrupt" if end.get("abrupt") else "closed"
        else:
            status = "current" if sid == current else "open"
        rows.append({"session_id": sid, "actor": first.get("actor"), "machine": first.get("machine"),
                     "model": start.get("model") if start else None, "effort": start.get("effort") if start else None,
                     "start": first.get("ts"), "end": end.get("ts") if end else None, "status": status,
                     "hours": round(days_between(t0, t1) * 24, 2) if t0 and t1 else None,
                     "readings_start": before, "readings_end": after, "change": change,
                     "has_start": start is not None,
                     "records": len(recs)})
    rows.sort(key=lambda x: in_time({"ts": x["start"]}))
    return rows


def pace(records: List[Dict[str, Any]], at: datetime, policy: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    who = people(records)
    latest: Dict[Tuple[str, str], Tuple[datetime, Dict[str, Any]]] = {}  # the actor is "" when only one is known
    for rec in records:
        t = parse_ts(rec.get("ts"))
        for u in held(rec, "plan_usage"):
            if not (t and isinstance(u.get("pct"), (int, float))):
                continue
            actor = str(rec.get("actor")) if len(who) > 1 else ""
            key = f"{u.get('provider')}:{u.get('window')}"
            if (key, actor) not in latest or t >= latest[(key, actor)][0]:
                latest[(key, actor)] = (t, u)
    out: Dict[str, Any] = {}
    for (key, actor), (t, u) in sorted(latest.items()):
        provider, window = key.split(":", 1)
        active = active_overrides([x for x in records if by_actor(x, actor)], at)
        shown = f"{key} ({actor})" if actor else key
        pct = u["pct"]
        row: Dict[str, Any] = {"pct": pct, "read_at": t.isoformat(timespec="seconds"),
                               "age_hours": round(days_between(t, at) * 24, 1)}
        w = window_of(policy, provider, window)
        if w is None:
            row.update({"line": None, "over": None, "why": f"no {window} window for {provider} in the registry"})
            out[shown] = row
            continue
        row["kind"] = w.get("kind")
        if w.get("kind") in ("weekly", "daily"):
            period = 7.0 if w["kind"] == "weekly" else 1.0
            reset = reg.last_reset(w, t)
            if reset is None:
                row.update({"line": None, "over": None, "why": f"{window} reset time for {provider} unknown"})
            else:
                days = days_between(reset, t)
                row.update({"days_since_reset": round(days, 2), "stale": reg.last_reset(w, at) != reset})
                if "slack_pct" in w:
                    line = round(100 * days / period + w["slack_pct"], 1)
                    row.update({"line": line, "over": pct > line})
                else:
                    row.update({"line": None, "over": None, "why": f"no pace line for {provider}:{window} (slack_pct)"})
        else:
            resets = parse_ts(u.get("resets_at"))
            row["resets_at"] = resets.isoformat(timespec="seconds") if resets else None
            row["stale"] = bool(resets and resets <= at)
        if "stop_pct" in w:
            row["stop_pct"] = w["stop_pct"]
            row["fan_out_stopped"] = pct >= w["stop_pct"] and not row.get("stale")
            limit = (policy.get(provider) or {}).get("at_limit")
            if isinstance(limit, dict) and isinstance(limit.get("spill_to"), str):
                row["spills_to"] = limit["spill_to"]  # D83: past the stop level, use is metered spend
        if key in active and (row.get("over") or row.get("fan_out_stopped")):
            row["overridden"] = active[key]
        out[shown] = row
    for provider, settings in sorted(policy.items()):
        if provider.startswith("_"):
            continue
        for actor in who:
            end = f" ({actor})" if actor else ""
            if isinstance(settings.get("balance"), dict):
                out[f"{provider}:balance{end}"] = balance_row(records, actor, at, policy, provider, settings["balance"])
            if isinstance(settings.get("key"), dict):
                out[f"{provider}:key{end}"] = key_row([x for x in records if by_actor(x, actor)], at, provider, settings["key"])
    return out


def key_row(records: List[Dict[str, Any]], at: datetime, provider: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """The harness key's own figures from its latest reading (D69); never the account's balance."""
    reading: Optional[Tuple[datetime, Dict[str, Any]]] = None
    for rec in records:
        t = parse_ts(rec.get("ts"))
        for k in held(rec, "keys"):
            if t and k.get("provider") == provider and (reading is None or t >= reading[0]):
                reading = (t, k)
    warn = cfg.get("expiry_warn_days", 14)
    row: Dict[str, Any] = {"kind": "key", "expiry_warn_days": warn}
    if reading is None:
        row.update({"read_at": None, "stopped": None,
                    "why": f"no key reading; the person runs `harness log reading --key {provider}` (D68 (6))"})
        return row
    t, k = reading
    expires = parse_ts(k.get("expires_at"))
    days = round(days_between(at, expires), 1) if expires else None
    remaining = k.get("limit_remaining_usd")
    row.update({"read_at": t.isoformat(timespec="seconds"), "age_hours": round(days_between(t, at) * 24, 1),
                "limit_usd": k.get("limit_usd"), "limit_remaining_usd": remaining, "limit_reset": k.get("limit_reset"),
                "usage_daily_usd": k.get("usage_daily_usd"), "expires_at": k.get("expires_at"),
                "days_to_expiry": days,
                "cap_spent": isinstance(remaining, (int, float)) and remaining <= 0,
                "expired": days is not None and days <= 0,
                "expiring": days is not None and 0 < days <= warn})
    row["stopped"] = row["expired"]
    return row


def active_overrides(records: List[Dict[str, Any]], at: datetime) -> Dict[str, Dict[str, Any]]:
    """provider:window -> the latest override still in force at `at` (D65)."""
    out: Dict[str, Dict[str, Any]] = {}
    for rec in sorted((x for x in records if x.get("record_type") == "override"), key=in_time):
        start, end = parse_ts(rec.get("ts")), parse_ts(rec.get("expires_at"))
        if start and end and start <= at < end:
            out[f"{rec.get('provider')}:{rec.get('window')}"] = {
                "by": rec.get("actor"), "reason": rec.get("reason"), "expires_at": rec.get("expires_at")}
    return out


def overrides(records: List[Dict[str, Any]], at: datetime) -> Dict[str, Any]:
    recent = [x for x in records if x.get("record_type") == "override"
              and (lambda t: t is not None and 0 <= days_between(t, at) < 7)(parse_ts(x.get("ts")))]
    by: Dict[str, int] = {}
    for x in recent:
        key = f"{x.get('provider')}:{x.get('window')}"
        by[key] = by.get(key, 0) + 1
    active = {key + (f" ({actor})" if actor else ""): ov for actor in people(records)
              for key, ov in active_overrides([x for x in records if by_actor(x, actor)], at).items()}
    return {"last_7_days": len(recent), "by_window": by, "active": active}


def billed_pools(records: List[Dict[str, Any]], policy: Dict[str, Dict[str, Any]]) -> Dict[int, Optional[Set[str]]]:
    """id(attempt or decision) -> the metered pools its money may have come from: one when the log settles it, None when
    that is not known.

    What was written after an attempt never moves its money. In order: its own cost.provider; the task record its own
    session had written by then; else the providers of its model, with those that other sessions' task records of that
    time name. Another session's record can add a doubt and never settles it alone: it may have come in with a merge
    long after, whatever its time says. Metered money on a plan that spills is the pool's it spills to (D83)."""
    registry = policy.get("_registry") or {}

    def pool(name: Optional[str]) -> Optional[str]:
        # a provider the registry does not have is a slip of the pen: the money went somewhere, and it is not known where
        if name is None or name.startswith("_") or name not in policy:
            return None
        target = reg.metered_pool(policy[name], name)
        return target if target in policy else None

    tasks: Dict[Any, List[Tuple[Optional[datetime], Dict[str, Any]]]] = {}
    for rec in records:
        if rec.get("record_type") == "task":
            tasks.setdefault(rec.get("task_id"), []).append((parse_ts(rec.get("ts")), rec))
    latest: Dict[Tuple[Any, Tuple[str, str]], Dict[str, Any]] = {}  # records come in the order each log holds them
    out: Dict[int, Optional[Set[str]]] = {}
    for rec in records:
        at = (rec.get("task_id"), session_of(rec))
        if rec.get("record_type") == "task":
            latest[at] = rec
        if rec.get("record_type") not in ("attempt", "decision"):
            continue
        pools: Set[Optional[str]] = set()
        named = (rec.get("cost") or {}).get("provider") or (rec.get("provider") if rec["record_type"] == "decision" else None)
        if isinstance(named, str):
            pools = {named}
        elif rec["record_type"] == "attempt":  # a decision has no task and no model: its provider is named or unknown
            when, own = parse_ts(rec.get("ts")), at in latest
            before = [latest[at]] if own else [task for t, task in tasks.get(rec.get("task_id"), [])
                                               if t and when and t <= when and session_of(task) != session_of(rec)]
            for task in before:
                routing = task.get("routing") or {}
                if isinstance(routing.get("provider"), str):
                    pools.add(routing["provider"])
                else:
                    pools.update(reg.providers_of_model(registry, routing.get("model_id") or rec.get("model_reported")))
            if not own or not pools:
                pools.update(reg.providers_of_model(registry, rec.get("model_reported")) or [None])
        billed = {pool(name) for name in pools}
        out[id(rec)] = {name for name in billed if name} if billed and None not in billed else None
    return out


def balance_row(records: List[Dict[str, Any]], actor: str, at: datetime, policy: Dict[str, Dict[str, Any]],
                provider: str, settings: Dict[str, Any]) -> Dict[str, Any]:
    """This person's latest balance ("" for the only one), less every spend in `records` that billed the provider since."""
    reading: Optional[Tuple[datetime, Dict[str, Any], int]] = None
    for i, rec in enumerate(records):
        t = parse_ts(rec.get("ts"))
        for b in held(rec, "balances") if t and by_actor(rec, actor) else []:
            if b.get("provider") == provider and isinstance(b.get("usd"), (int, float)) and (reading is None or t >= reading[0]):
                reading = (t, b, i)
    row: Dict[str, Any] = {"kind": "balance", "reserve_usd": settings.get("reserve_usd"),
                           "max_age_days": settings.get("max_age_days", 7)}
    if reading is None:
        row.update({"usd": None, "estimate_usd": None, "stopped": None,
                    "why": f"no balance reading for {provider}; a metered call needs the person's go"})
        return row
    t, b, read_at = reading
    billed = billed_pools(records, policy)
    spent, unreported, unattributed = 0.0, 0, 0
    for i, rec in enumerate(records):
        rt = parse_ts(rec.get("ts"))
        if rec.get("record_type") not in ("attempt", "decision") or not rt or rt < t:
            continue
        if rt == t and i < read_at and session_of(rec) == session_of(records[read_at]):
            continue  # the same second: a log's own order settles it; between two logs it is counted
        cost = rec.get("cost") or {}
        pools = billed[id(rec)]
        if pools is not None and provider not in pools:
            continue
        if pools is None or len(pools) > 1:  # D82, RV-1: metered spend that may be on any of several pools is never zero
            unattributed += cost.get("basis") == "metered" or isinstance(cost.get("spend_usd"), (int, float))
            continue
        if isinstance(cost.get("spend_usd"), (int, float)):
            spent += cost["spend_usd"]
        elif cost.get("basis") == "metered":
            unreported += 1
    age = days_between(t, at)
    estimate = round(b["usd"] - spent, 4)
    row.update({"usd": b["usd"], "read_at": t.isoformat(timespec="seconds"), "source": b.get("source"),
                "age_days": round(age, 2), "own_spend_since_usd": round(spent, 4),
                "unreported_metered_calls": unreported, "unattributed_metered_attempts": unattributed,
                "estimate_usd": estimate, "stale": age > row["max_age_days"]})
    if row["stale"]:
        row.update({"stopped": None, "why": f"the reading is {age:.1f} days old (over {row['max_age_days']:g}): "
                    "unknown; a metered call needs the person's go"})
    elif unattributed:
        row.update({"stopped": None, "why": f"{unattributed} metered call(s) since the reading may have billed "
                    f"{provider} or another pool, and the log does not settle which: unknown; "
                    "a metered call needs the person's go (D82)"})
    elif not isinstance(row["reserve_usd"], (int, float)):
        row.update({"stopped": None, "why": f"no reserve_usd set for {provider} (personal layer)"})
    else:
        row["stopped"] = estimate <= row["reserve_usd"]
    return row


def first_try_samples(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """D90's samples, one per (task, model, effort): the first judged attempt of each group, with
    the model, effort and task type it is credited to: those of the task record its own session had written by then,
    so that sending the task to another model later leaves what the first one did where it was. A session that wrote
    the task record only afterwards is credited by that one; the type alone may come from another session's."""
    latest: Dict[Tuple[Any, Any], Dict[str, Any]] = {}  # (task_id, session) -> that session's task record so far
    first_own: Dict[Tuple[Any, Any], Dict[str, Any]] = {}
    task_type: Dict[Any, Any] = {}
    by_then: Dict[int, Dict[str, Any]] = {}
    for x in records:
        at = (x.get("task_id"), session_of(x))
        if x.get("record_type") == "task":
            latest[at] = x
            first_own.setdefault(at, x)
            task_type[x.get("task_id")] = x.get("task_type")
        elif x.get("record_type") == "attempt" and at in latest:
            by_then[id(x)] = latest[at]

    def task_of(x: Dict[str, Any]) -> Dict[str, Any]:
        return by_then.get(id(x)) or first_own.get((x.get("task_id"), session_of(x))) or {}

    groups: Dict[Tuple[Any, str, str], List[Dict[str, Any]]] = {}
    for x in records:
        if x.get("record_type") != "attempt" or (x.get("gate") or {}).get("verdict") not in ("PASS", "FAIL"):
            continue
        routing = task_of(x).get("routing") or {}
        model = routing.get("model_id") or routing.get("spawn_alias")
        effort = routing.get("effort") if model else None
        model = model or x.get("model_reported") or "unknown"
        groups.setdefault((x.get("task_id"), str(model), str(effort or "effort unknown")), []).append(x)
    samples = []
    for (task_id, model, effort), recs in groups.items():
        first = min(recs, key=lambda x: (parse_ts(x.get("ts")) or datetime.max.replace(tzinfo=timezone.utc),
                                         x.get("attempt") or 0))
        samples.append({"task_id": task_id, "model": model, "effort": effort,
                        "task_type": task_of(first).get("task_type") or task_type.get(task_id) or "unknown (no task record)",
                        "passed": first["gate"]["verdict"] == "PASS"})
    return samples


def rate_cells(samples: List[Dict[str, Any]], key: Any) -> Dict[str, Dict[str, Any]]:
    cells: Dict[str, Dict[str, Any]] = {}
    for s in samples:
        cell = cells.setdefault(key(s), {"n": 0, "passed": 0})
        cell["n"] += 1
        cell["passed"] += s["passed"]
    for cell in cells.values():
        cell["rate"] = round(cell["passed"] / cell["n"], 3)
    return cells


def first_try(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """D90: one sample per (task, model, effort); see the module docstring."""
    return rate_cells(first_try_samples(records), lambda s: f"{s['model']} {s['effort']} | {s['task_type']}")


def gates(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    counts = {"PASS": 0, "FAIL": 0, "ERROR": 0}
    for x in records:
        if x.get("record_type") == "attempt":
            verdict = (x.get("gate") or {}).get("verdict")
            if verdict in counts:
                counts[verdict] += 1
    n = sum(counts.values())
    return {"n": n, **counts, "error_rate": round(counts["ERROR"] / n, 3) if n else None}


def kills(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    att = [x for x in records if x.get("record_type") == "attempt"]
    by_rule: Dict[str, int] = {}
    for x in att:
        if x.get("kill_rule"):
            by_rule[x["kill_rule"]] = by_rule.get(x["kill_rule"], 0) + 1
    stated = [x for x in att if isinstance(x.get("same_error_stated"), bool)]
    return {"attempts": len(att), "kill_rule": by_rule,
            "coached_instead_of_killed": sum(1 for x in att if x.get("coached_instead_of_killed") is True),
            "same_error_stated": len(stated),
            "same_error_disagreements": sum(1 for x in stated if isinstance(x.get("same_error_as_previous"), bool)
                                            and x["same_error_stated"] != x["same_error_as_previous"])}


def leaves(node: Any, prefix: str = "") -> Dict[str, Any]:
    """Field paths to values; plan_usage entries are keyed by window, other lists are values."""
    out: Dict[str, Any] = {}
    if isinstance(node, dict):
        for k, val in node.items():
            if not prefix and k in SKIP_FIELDS:
                continue
            path = f"{prefix}.{k}" if prefix else k
            if k == "plan_usage" and isinstance(val, list):
                for u in val:
                    if isinstance(u, dict):
                        out[f"plan_usage[{u.get('window')}].pct"] = u.get("pct")
            elif isinstance(val, dict):
                out.update(leaves(val, path))
            else:
                out[path] = val
    return out


def known_fields() -> Dict[str, set]:
    """The top-level fields the rule set names, by record type. A null-field flag is about a field the
    tool writes: a record may carry others (an older version's, a person's own), and they are not flagged."""
    record = v.load_rules("evidence-log")[0].get("record") or {}
    base = set(record.get("properties") or {})
    cases = (record.get("switch") or {}).get("cases") or {}
    return {kind: base | set((case or {}).get("properties") or {}) for kind, case in cases.items()}


def null_fields(rows: List[Dict[str, Any]], records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    order = [(str(row["actor"]), row["session_id"]) for row in rows]
    known = known_fields()
    by_session_type: Dict[Tuple[Tuple[str, str], str], List[Dict[str, Any]]] = {}
    for x in records:
        by_session_type.setdefault((session_of(x), str(x.get("record_type"))), []).append(leaves(x))
    fields: Dict[str, set] = {}
    for (_, kind), recs in by_session_type.items():
        for leaf in recs:
            fields.setdefault(kind, set()).update(
                path for path in leaf if path.replace("[", ".").split(".")[0] in known.get(kind, ()))
    out = []
    for kind, paths in sorted(fields.items()):
        seq = [sid for sid in order if (sid, kind) in by_session_type]
        for path in sorted(paths):
            run = 0
            for sid in reversed(seq):
                if all(leaf.get(path) is None for leaf in by_session_type[(sid, kind)]):
                    run += 1
                else:
                    break
            if run >= NULL_RUN:
                out.append({"record_type": kind, "field": path, "null_sessions": run, "of": len(seq)})
    return out


def board(root: str, current: Optional[str]) -> Tuple[int, Dict[str, Any], List[str], str]:
    files, pairs = load(root)
    if not files:
        return r.ERROR, {}, [], f"ERROR scoreboard: no evidence logs in {os.path.join(root, LOG_DIR)}"
    code, lines, result = v.validate(files, "evidence-log", discover_root=False, shared=False)
    records = [rec for _, rec in pairs]
    policy, policy_note = usage_policy(root)
    rows = sessions(records, current, policy)
    data = {"root": root, "files": len(files), "records": len(records),
            "validation": {"verdict": r.verdict_of_code(code), "result": result},
            "sessions": rows, "pace": pace(records, now(), policy), "pace_note": policy_note,
            "overrides": overrides(records, now()), "first_try": first_try(records),
            "gates": gates(records), "kills": kills(records), "null_fields": null_fields(rows, records)}
    open_ids = [x["session_id"][:8] for x in rows if x["status"] == "open"]
    summary = (f"{len(rows)} session(s), {len(open_ids)} open"
               + (f" ({', '.join(open_ids)})" if open_ids else "")
               + f", {data['gates']['n']} attempt(s), {len(data['null_fields'])} null-field flag(s)")
    if code == r.PASS:
        return r.PASS, data, [], f"PASS scoreboard: {summary}"
    detail = [line for line in lines if ": warning: " not in line]
    return r.FAIL, data, detail, f"FAIL scoreboard: logs do not validate ({result.split(': ', 1)[1]}); {summary}"


def fmt(x: Any) -> str:
    return "unknown" if x is None else (f"{x:g}" if isinstance(x, float) else str(x))


def text(data: Dict[str, Any]) -> List[str]:
    out = [f"evidence logs: {data['files']} file(s), {data['records']} record(s), {data['validation']['result']}", "",
           "sessions (oldest first)"]
    for s in data["sessions"]:
        out.append(f"  {s['session_id'][:8]}  {s['start']}  {s['status']:<7} {fmt(s['model'])} {fmt(s['effort'])}"
                   f"  {fmt(s['hours'])} h  {s['actor']}@{s['machine']}" + ("" if s["has_start"] else "  NO session_start"))
        for key, c in s["change"].items():
            a, b = s["readings_start"].get(key), s["readings_end"].get(key)
            delta = f"+{fmt(c['delta'])}" if c["delta"] is not None else "change unknown"
            out.append(f"      {key}: {fmt(a)} -> {fmt(b)}  {delta}" + (f" ({c['why']})" if c["why"] else ""))
    out += ["", "pace (D19; latest reading per window)"] + ([f"  {data['pace_note']}"] if data.get("pace_note") else [])
    for key, p in data["pace"].items():
        out.append(f"  {key}: " + {"balance": balance_text, "key": key_text}.get(p.get("kind"), pace_text)(key, p))
    o = data["overrides"]
    out.append(f"  overrides (D65): {o['last_7_days']} in the last 7 days"
               + (f" ({', '.join(f'{k} {n}' for k, n in sorted(o['by_window'].items()))})" if o["by_window"] else ""))
    out += ["", "first-try pass rate (model effort | task type; one sample per task per model and effort, D90)"]
    out += [f"  {k}: {c['passed']}/{c['n']} = {c['rate']:.0%}" for k, c in sorted(data["first_try"].items())] \
        or ["  no judged attempts logged yet (n=0)"]
    g = data["gates"]
    out += ["", f"gates: {g['n']} attempt(s), PASS {g['PASS']}, FAIL {g['FAIL']}, ERROR {g['ERROR']}, "
                f"ERROR rate {fmt(g['error_rate'])}"]
    k = data["kills"]
    out.append(f"kills: {json.dumps(k['kill_rule']) if k['kill_rule'] else 'none'}; "
               f"coached instead of killed: {k['coached_instead_of_killed']} of {k['attempts']} attempt(s); "
               f"orchestrator's same-error view disagreed with the signature {k['same_error_disagreements']} of "
               f"{k['same_error_stated']} time(s) stated (D39)")
    out += ["", f"null fields (null in each of the last {NULL_RUN} sessions with that record type: candidates to drop)"]
    out += [f"  {n['record_type']}.{n['field']}: null in the last {n['null_sessions']} of {n['of']} session(s)"
            for n in data["null_fields"]] or ["  none"]
    return out


def pace_text(key: str, p: Dict[str, Any]) -> str:
    provider = key.split(":")[0]
    line = f"{fmt(p['pct'])}% read {p['read_at']} ({fmt(p['age_hours'])} h ago)"
    if p.get("kind") == "rolling":
        line += f"; resets {p['resets_at']}" if p.get("resets_at") else "; reset not given with the reading"
        line += "; that reset has passed, so this reading is stale" if p.get("stale") else ""
    elif "days_since_reset" in p and p["line"] is None:
        line += f" at {fmt(p['days_since_reset'])} days since reset; {p['why']}"
    elif "line" in p:
        if p["line"] is None:
            line += f"; {p['why']}"
        else:
            line += (f"; line {fmt(p['line'])}% at {fmt(p['days_since_reset'])} days since reset: "
                     + (f"OVER: propose scripts or another pool before fan-out on {provider}" if p["over"] else "under"))
        line += f"; a {p.get('kind', 'weekly')} reset has passed since, so this reading is stale" if p.get("stale") else ""
    if p.get("fan_out_stopped"):
        line += f"; at or over {fmt(p['stop_pct'])}%: no new fan-out"
        if p.get("spills_to"):
            line += f"; past here the plan spills to {p['spills_to']}: metered spend, each use needs a yes (D83, D6)"
    if p.get("overridden"):
        ov = p["overridden"]
        line += f"; OVER, overridden by {ov['by']}: {ov['reason']} (until {ov['expires_at']})"
    return line


def balance_text(key: str, p: Dict[str, Any]) -> str:
    if p["usd"] is None:
        return p["why"]
    line = (f"${fmt(p['usd'])} read {p['read_at']} ({fmt(p['age_days'])} days ago); own reported spend since "
            f"${fmt(p['own_spend_since_usd'])}, so at most ${fmt(p['estimate_usd'])} (other users of the account "
            "are not seen)")
    if p["unreported_metered_calls"]:
        line += f"; {p['unreported_metered_calls']} metered call(s) reported no cost"
    if p["stopped"] is None:
        return line + f"; {p['why']}"
    return line + (f"; at or below the ${fmt(p['reserve_usd'])} reserve: no new metered call" if p["stopped"]
                   else f"; reserve ${fmt(p['reserve_usd'])}: above it")


def key_text(key: str, p: Dict[str, Any]) -> str:
    if p["read_at"] is None:
        return p["why"]
    money = (lambda x: "unknown" if x is None else f"${x:g}")
    cap = (f"{money(p['limit_remaining_usd'])} of {money(p['limit_usd'])} left"
           + (f" (resets {p['limit_reset']})" if p["limit_reset"] else "") if p["limit_usd"] is not None else "no cap set")
    line = (f"{cap}; used today {money(p['usage_daily_usd'])}; read {p['read_at']} ({fmt(p['age_hours'])} h ago)"
            " (the key's own figures, not the account balance)")
    if p["cap_spent"]:
        line += "; the key's cap was spent when read: the provider refuses calls until it resets"
    if p["expires_at"] is None:
        return line + "; no expiry date set: WARN, D68 wants one (90 days)"
    if p["expired"]:
        return line + f"; EXPIRED {p['expires_at']}: no metered call; make a new key (D68)"
    line += f"; expires {p['expires_at']} (in {fmt(p['days_to_expiry'])} days)"
    return line + (f": WARN, within {fmt(p['expiry_warn_days'])} days; make a new key before then (D68)"
                   if p["expiring"] else "")


def main(argv: List[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="harness scoreboard", description=__doc__.splitlines()[0])
    ap.add_argument("--root", help="the checkout whose .harness/log/ is read (default: the one holding the current directory)")
    ap.add_argument("--json", action="store_true", help="print the board as one JSON object")
    args = ap.parse_args(argv)
    root = args.root or find_root(os.getcwd())
    if root is None:
        print("ERROR scoreboard: not in a git checkout; pass --root", file=sys.stderr)
        return r.ERROR
    current = next((os.environ[k] for k in SESSION_ENV if os.environ.get(k)), None)
    code, data, detail, result = board(root, current)
    if args.json:
        print(json.dumps(dict(data, result=result)))
        return code
    stream = sys.stdout if code == r.PASS else sys.stderr
    for line in (text(data) if data else []) + detail[: r.MAX_DETAIL]:
        print(line, file=stream)
    print(result, file=stream)
    return code
