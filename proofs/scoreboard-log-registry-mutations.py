#!/usr/bin/env python3
"""Mutation proof for the faults the contract reviews of 2026-12-23 and 2026-12-26 found in the scoreboard, the log and the registry.

Each mutation puts one fault back in a copy of the repository and runs that group's controls there. The
proof passes when each turns exactly the expected controls red, and the unmutated groups turn none red.
Run from the repository's root: python3 proofs/scoreboard-log-registry-mutations.py [part of a name ...]
"""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

B = "positive-balance-"
MUTATIONS = [  # (what goes wrong, controls, file, old, new, what must go red)
    ("one set of lines for everyone", "scoreboard", "scoreboard.py", 'return actors if len(actors) > 1 else [""]', 'return [""]',
     {"positive-two-people", "positive-two-people-one-balance"}),
    ("an override is everyone's", "scoreboard", "scoreboard.py", "by_actor(x, actor)], at)\n        shown", "True], at)\n        shown",
     {"positive-two-people"}),
    ("active overrides are listed without a name", "scoreboard", "scoreboard.py", "for actor in people(records)\n", 'for actor in [""]\n',
     {"positive-two-people-one-balance"}),
    ("a session is its ID, whoever's", "scoreboard", "scoreboard.py", 'return str(rec.get("actor")), str(rec.get("session_id"))',
     'return "", str(rec.get("session_id"))', {"positive-two-people-one-session-id", "positive-null-field", "positive-null-field-not-in-rules"}),
    ("a reading counts in any record", "scoreboard", "scoreboard.py", ' if rec.get("record_type") in READINGS[name] else None', "",
     {"positive-reading-in-another-kind-of-record"}),
    ("a session's own task record is no better than another's", "scoreboard", "scoreboard.py", 'parse_ts(rec.get("ts")), at in latest\n', 'parse_ts(rec.get("ts")), False\n',
     {B + "provider-not-in-the-registry", B + "stop"}),
    ("a session's last task record counts, though written later", "scoreboard", "scoreboard.py",
     '    for rec in records:\n        at = (rec.get("task_id"), session_of(rec))\n',
     '    for rec in sorted(records, key=lambda x: x.get("record_type") != "task"):\n        at = (rec.get("task_id"), session_of(rec))\n',
     {B + "task-rerouted-after-the-spend", B + "task-written-only-after-the-spend"}),
    ("another session's later task record counts", "scoreboard", "scoreboard.py", "if t and when and t <= when and", "if t and when and",
     {B + "task-written-only-after-the-spend"}),
    ("another session's task record settles it", "scoreboard", "scoreboard.py", "if not own or not pools:", "if not pools:",
     {B + "task-of-the-same-second", B + "task-of-an-earlier-session-against-the-model", B + "task-of-an-earlier-session-and-no-model"}),
    ("an attempt with no model is settled by another session", "scoreboard", "scoreboard.py", ' or [None])\n        billed', ')\n        billed',
     {B + "task-of-an-earlier-session-and-no-model"}),
    ("a provider the registry lacks takes the money away", "scoreboard", "scoreboard.py", "name not in policy:\n            return None", "name not in policy:\n            return name",
     {B + "provider-not-in-the-registry", B + "provider-gone-and-one-left"}),
    ("not known where is every provider there is", "scoreboard", "scoreboard.py", "if billed and None not in billed else None",
     'if billed and None not in billed else {n for n in policy if n[0] != "_"}', {B + "provider-gone-and-one-left"}),
    ("a plan that spills keeps the money", "scoreboard", "scoreboard.py", "target = reg.metered_pool(policy[name], name)", "target = name",
     {B + "spend-on-a-plan-that-spills"}),
    ("an attempt is credited to the task record written last", "scoreboard", "scoreboard.py", "return by_then.get(id(x)) or first_own.get(", "return latest.get(",
     {"positive-first-try-rerouted-after-an-attempt"}),
    ("the task type is anyone's", "scoreboard", "scoreboard.py", 'task_of(first).get("task_type") or task_type', "task_type",
     {"positive-first-try-type-of-another-session"}),
    ("spend on one of several pools is passed over", "scoreboard", "scoreboard.py", "            unattributed += cost", "            0 and cost",
     {B + "ambiguous-spend", B + "decision-names-no-provider", B + "provider-not-in-the-registry", B + "task-of-the-same-second",
      B + "task-records-disagree", B + "provider-gone-and-one-left", B + "task-of-an-earlier-session-against-the-model",
      B + "task-of-an-earlier-session-and-no-model"}),
    ("spend in the reading's second is not seen", "scoreboard", "scoreboard.py", "or not rt or rt < t:", "or not rt or rt <= t:",
     {B + "spend-in-the-same-second"}),
    ("a log's order is not looked at", "scoreboard", "scoreboard.py", "if rt == t and i < read_at", "if False and i < read_at",
     {B + "spend-just-before-the-reading"}),
    ("a decision's cost group is not read", "scoreboard", "scoreboard.py", '(rec.get("cost") or {}).get("provider") or', "rec['record_type'] == 'attempt' and (rec.get('cost') or {}).get('provider') or",
     {B + "spend-of-a-decision"}),
    ("a reset anyone reported is taken", "log", "log.py", 'if at and rec.get("actor") == actor and', "if at and", {"negative-override-reset-of-another-person"}),
    ("times are compared as text", "log", "log.py", 'at = parse_ts(rec.get("ts"))\n        for u in held', 'at = str(rec.get("ts"))\n        for u in held',
     {"positive-override-reset-of-the-latest-moment"}),
    ("the task's provider is not written down", "log", "log.py", '        return charged(routing["provider"], "the task record")\n', "        return None\n",
     {"positive-attempt-metered-provider-written-from-the-task", "positive-attempt-metered-provider-of-a-plan-that-spills",
      "error-attempt-metered-task-provider-unknown"}),
    ("the model's provider is not written down", "log", "log.py", 'return charged(found[0], f"the registry\'s entry for {model}") if found else None', "return None",
     {"positive-attempt-metered-provider-written-from-the-model", "error-attempt-metered-model-provider-unknown"}),
    ("a misspelt provider is accepted", "log", "log.py", "if reg and name not in providers:", "if False:",
     {"error-attempt-metered-task-provider-unknown", "error-attempt-metered-model-provider-unknown"}),
    ("a plan that spills is written down", "log", "log.py", "return registry.metered_pool(providers.get(name), name)", "return name",
     {"positive-attempt-metered-provider-of-a-plan-that-spills"}),
    ("metered spend with no provider is accepted", "log", "log.py", "    if reg and not found:", "    if False:", {"error-attempt-metered-no-provider"}),
    ("an unreadable file is taken for no file", "registry", "registry.py", "    except (FileNotFoundError, NotADirectoryError):\n        return None\n",
     "    except OSError:\n        return None\n", {"error-sync-cannot-read-file"}),
    ("a failed read is not caught", "registry", "registry.py", "    except OSError as exc:  # before anything is written",
     "    except ZeroDivisionError as exc:  # before anything is written", {"error-sync-cannot-read-file", "error-sync-cannot-read-folder"}),
    ("a file that is not UTF-8 is not read", "registry", "registry.py", 'encoding="utf-8", errors="replace") as fh', 'encoding="utf-8") as fh',
     {"negative-sync-conflict-not-utf-8"}),
]


def run(group, file=None, old="", new=""):
    """(the controls that went red, how many ran), or a sentence saying why there is no answer."""
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("bin", "harnesslib", "fixtures"):
            shutil.copytree(name, os.path.join(tmp, name), symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        if file:
            path = os.path.join(tmp, "harnesslib", file)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            if text.count(old) != 1:
                return f"the text to change is there {text.count(old)} times"
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text.replace(old, new))
        p = subprocess.run([sys.executable, os.path.join(tmp, "bin", "harness"), "selftest", group], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    lines = p.stdout.decode("utf-8", "replace").splitlines()
    if p.returncode not in (0, 1) or b"selftest:" not in p.stdout + p.stderr:
        return f"the selftest did not finish (exit {p.returncode})"
    red = {line.split()[1].rstrip(":").split("/")[1] for line in lines if line.startswith("BAD ")}
    return red, len(red) + sum(line.startswith("ok ") for line in lines)


def main():
    only = sys.argv[1:]
    jobs = [(f"unmutated {g}", g, None, "", "", set()) for g in sorted({m[1] for m in MUTATIONS})]
    jobs += [m for m in MUTATIONS if not only or any(o in m[0] for o in only)]
    wrong = 0
    with ThreadPoolExecutor(5) as pool:
        for job, got in zip(jobs, pool.map(lambda j: run(*j[1:5]), jobs)):
            ok = not isinstance(got, str) and got[0] == job[5] and got[1] > 0
            wrong += not ok
            print(f"{'ok  ' if ok else 'BAD '} {job[0]}: " + (got if isinstance(got, str) else f"{got[1]} ran, red {sorted(got[0])}"), flush=True)
    print(f"{'FAIL' if wrong else 'PASS'} scoreboard-log-registry mutation proof: {len(jobs)} run(s), {wrong} wrong" + (" (a part: this is not the proof)" if only else ""))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
