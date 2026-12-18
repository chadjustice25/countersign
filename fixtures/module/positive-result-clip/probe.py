"""Hand-checked cases for result.clip_ids."""
import sys

from harnesslib import result as r

problems = []


def check(name, got, want):
    if got != want:
        problems.append(f"{name}: {got!r}, expected {want!r}")


check("short", r.clip_ids("ERROR content: short [nothing-read]"), "ERROR content: short [nothing-read]")
path = "/tmp/" + "deep/" * 60
line = f"ERROR content: the folder at {path}folder holds 0123abcd0123 [nothing-read]; run `harness content check`"
got = r.clip_ids(line)
check("long length", len(got), 300)
check("long tail", got[-18:], "... [nothing-read]")
check("long head", got[:-18], line[:300 - 18])
check("plain clip loses it", "[nothing-read]" in r.clip(line), False)
across = "x" * 290 + " [nothing-read] tail " + "y" * 50  # the id straddles the cut: kept once
got = r.clip_ids(across)
check("straddling, once", got.count("[nothing-read]"), 1)
check("straddling, at the end", got.endswith("... [nothing-read]"), True)
early = "a" * 280 + " [bad-arguments] " + "b" * 80 + " [nothing-read]"  # the tail's room pushes the first id out too
got = r.clip_ids(early)
check("settles", got.endswith("... [bad-arguments] [nothing-read]"), True)
check("settles, length", len(got) <= 300, True)
counts = "FAIL lint: " + "z" * 290 + " 3 error(s): unknown-field x2, nothing-read x1"
check("counts", r.clip_ids(counts).endswith("... unknown-field x2 nothing-read x1"), True)
many = "FAIL x: " + "q" * 280 + " " + ", ".join(f"id-{n} x1" for n in range(60))
got = r.clip_ids(many)
check("many, length", len(got) <= 300, True)
check("many, counted", got.endswith("(+43 more)"), True)
check("no ids", r.clip_ids("p" * 500), r.clip("p" * 500))
check("a bracketed word is not an id", r.clip_ids("w" * 400 + " [note]"), r.clip("w" * 400 + " [note]"))
check("one word in brackets is not an id", r.clip_ids("w" * 400 + " [exposed]"), r.clip("w" * 400 + " [exposed]"))
check("one word in a count is not an id", r.clip_ids("s" * 300 + " 3 error(s): todo x3"), r.clip("s" * 300 + " 3 error(s): todo x3"))
import os, re  # every finding id the harness writes is hyphenated or in SINGLE_WORD_IDS (LF-2)
here = os.path.dirname(os.path.abspath(r.__file__))
bare = sorted({m for f in os.listdir(here) if f.endswith(".py") and f != "validate.py"  # validate's Finding starts with a severity
               for m in re.findall(r'(?:Finding|\.add)\("([a-z][a-z0-9]*)"', open(os.path.join(here, f), encoding="utf-8").read())})
check("every id without a hyphen is listed", [b for b in bare if b not in r.SINGLE_WORD_IDS], [])
check("limit", len(r.clip_ids("v" * 100 + " [layer-link]", 60)), 60)
check("limit, id", r.clip_ids("v" * 100 + " [layer-link]", 60).endswith("... [layer-link]"), True)
if problems:
    print("FAIL module: " + "; ".join(problems)[:1500])
    sys.exit(r.FAIL)
print("PASS module: result lines keep their finding ids: under a long path, across the cut, in counts, many, none")
sys.exit(r.PASS)
