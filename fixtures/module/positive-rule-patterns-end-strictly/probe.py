"""No pattern in a shipped rule set ends in `$`: in Python `$` also matches before a line break at the
end of the text, so `^[0-9a-f]{64}$` accepts a hash followed by a newline. `\\Z` matches only at the end."""
import json
import os
import re
import sys

from harnesslib import result as r

RULES = os.path.join(os.path.dirname(os.path.abspath(r.__file__)), os.pardir, "rules")
problems = []
seen = patterns = 0


def walk(node, where):
    global patterns
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "pattern" and isinstance(value, str):
                patterns += 1
                if re.search(r"(?<!\\)\$$", value):
                    problems.append(f"{where}: ends in $")
                elif value.startswith("^") and re.search(value, "0\n") and not re.search(value, "0"):
                    problems.append(f"{where}: needs a line break at the end")
            else:
                walk(value, f"{where}.{key}")
    elif isinstance(node, list):
        for i, item in enumerate(node):
            walk(item, f"{where}[{i}]")


for name in sorted(os.listdir(RULES)):
    if name.endswith(".json"):
        with open(os.path.join(RULES, name), encoding="utf-8") as fh:
            walk(json.load(fh), name)
        seen += 1
if not seen or not patterns:
    print("ERROR module: no rule set, or no pattern, was found")
    sys.exit(r.ERROR)
if problems:
    print("FAIL module: " + "; ".join(problems)[:1500])
    sys.exit(r.FAIL)
print(f"PASS module: no pattern in the {seen} rule set(s) ends in $")
sys.exit(r.PASS)
