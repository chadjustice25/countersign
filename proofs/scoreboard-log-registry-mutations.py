#!/usr/bin/env python3
"""Mutation proof for the faults the contract reviews of 2026-12-23 found in the scoreboard, the log and the registry.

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
    ("a session's own task record is no better than another's", "scoreboard", "scoreboard.py", "at in latest\n", "False\n",
     {B + "provider-not-in-the-registry", B + "stop"}),
    ("a session's last task record counts, though written later", "scoreboard", "scoreboard.py",
     '    for rec in records:\n        at = (rec.get("task_id"), session_of(rec))\n',
     '    for rec in sorted(records, key=lambda x: x.get("record_type") != "task"):\n        at = (rec.get("task_id"), session_of(rec))\n',
     {B + "task-rerouted-after-the-spend", B + "task-written-only-after-the-spend"}),
    ("another session's later task record counts", "scoreboard", "scoreboard.py", "if t and when and t <= when and", "if t and when and",
     {B + "task-written-only-after-the-spend"}),
    ("a task record of the same second settles it", "scoreboard", "scoreboard.py", "sure = sure or t < when", "sure = True",
     {B + "task-of-the-same-second"}),
    ("a provider the registry lacks takes the money away", "scoreboard", "scoreboard.py", "pools if pools and pools <= known else known", "pools",
     {B + "decision-names-no-provider", B + "provider-not-in-the-registry"}),
    ("spend on one of several pools is passed over", "scoreboard", "scoreboard.py", "            unattributed += cost", "            0 and cost",
     {B + "ambiguous-spend", B + "decision-names-no-provider", B + "provider-not-in-the-registry", B + "task-of-the-same-second",
      B + "task-records-disagree"}),
    ("spend in the reading's second is not seen", "scoreboard", "scoreboard.py", "or not rt or rt < t:", "or not rt or rt <= t:",
     {B + "spend-in-the-same-second"}),
    ("a log's order is not looked at", "scoreboard", "scoreboard.py", "if rt == t and i < read_at", "if False and i < read_at",
     {B + "spend-just-before-the-reading"}),
    ("a decision's cost group is not read", "scoreboard", "scoreboard.py", '(rec.get("cost") or {}).get("provider") or', "rec['record_type'] == 'attempt' and (rec.get('cost') or {}).get('provider') or",
     {B + "spend-of-a-decision"}),
    ("a reset anyone reported is taken", "log", "log.py", 'if at and rec.get("actor") == actor and', "if at and", {"negative-override-reset-of-another-person"}),
    ("times are compared as text", "log", "log.py", 'at = parse_ts(rec.get("ts"))\n        for u in held', 'at = str(rec.get("ts"))\n        for u in held',
     {"positive-override-reset-of-the-latest-moment"}),
    ("the task's provider is not written down", "log", "log.py", '        return routing["provider"]\n', "        return None\n",
     {"positive-attempt-metered-provider-written-from-the-task"}),
    ("the model's provider is not written down", "log", "log.py", "return found[0] if found else None", "return None",
     {"positive-attempt-metered-provider-written-from-the-model"}),
    ("a misspelt provider is accepted", "log", "log.py", 'if reg and routing["provider"] not in', "if False and routing not in",
     {"error-attempt-metered-task-provider-unknown"}),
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
