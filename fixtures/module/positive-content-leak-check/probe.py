"""The content controls' own check that no private string is printed (an outside review, 2026-12-18).

Two ways it let one through: a string the JSON output wrote with an escape, and a term that is also the
name of one of the layer's keys."""
import json
import os
import sys
import tempfile

from harnesslib import result as r
from harnesslib import selftest

problems = []
if not selftest.leaked(["\u00e9l\u00e8ve"], "clean", json.dumps({"hits": [{"where": "\u00e9l\u00e8ve.txt"}]})):
    problems.append("a string the JSON output wrote with an escape was not found")
if selftest.leaked(["\u00e9l\u00e8ve"], "clean", json.dumps({"hits": [{"where": "<term 1>.txt"}]})):
    problems.append("a clean output was called a leak")
with tempfile.TemporaryDirectory() as tmp:
    layer = os.path.join(tmp, "content.json")

    def private(held: object) -> list:
        with open(layer, "w", encoding="utf-8") as fh:
            json.dump(held, fh)
        return selftest.case_terms(layer, os.path.join(tmp, "absent.json"))
    if "exclude" not in private({"terms": ["exclude", "zebrafish"]}):
        problems.append("a term that is also a key's name was not held private")
if problems:
    print("FAIL module: " + "; ".join(problems))
    sys.exit(r.FAIL)
print("PASS module: the leak check reads the JSON's strings as well as its text, and holds a term that is a key's name")
sys.exit(r.PASS)
