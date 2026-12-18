"""The content controls' own check that no private string is printed (an outside review, 2026-12-18).

Three ways it let one through: a string the JSON output wrote with an escape; a term that is also the
name of one of the layer's keys; and the places of a `public_in` the command itself would refuse."""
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
first = "0123456789abcdef0123456789abcdef01234567"
with tempfile.TemporaryDirectory() as tmp:
    layer = os.path.join(tmp, "content.json")

    def private(held: object) -> list:
        with open(layer, "w", encoding="utf-8") as fh:
            json.dump(held, fh)
        return selftest.case_terms(layer, os.path.join(tmp, "absent.json"))
    if "public_in" not in private({"terms": ["public_in", "zebrafish"]}):
        problems.append("a term that is also a key's name was not held private")
    got = private({"terms": [{"term": "zebrafish", "public_in": [{"where": ["quokka-lab"]}]}]})
    if "quokka-lab" not in got:
        problems.append("a place in a public_in with no repository was not held private")
    got = private({"terms": [{"term": "zebrafish", "public_in": [{"repository": first, "where": ["README.md"]}]}]})
    if "README.md" in got or first in got or "zebrafish" not in got:
        problems.append("a well-formed public_in's repository and places were held private, or its term was not")
    got = private({"terms": [{"term": "README.md", "public_in": [{"repository": first, "where": ["README.md"]}]}]})
    if "README.md" not in got:
        problems.append("a term that is also its own public place was not held private")
if problems:
    print("FAIL module: " + "; ".join(problems))
    sys.exit(r.FAIL)
print("PASS module: the leak check reads the JSON's strings as well as its text, holds a term that is a key's name, "
      "and lets through only the places of a public_in the command would take")
sys.exit(r.PASS)
