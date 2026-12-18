"""RV-6: the finite-number checks hold for callers that build records in memory.

The command-line controls cannot see these checks, because strictjson refuses NaN and infinity
when a file is read; these calls skip the file and reach the checks themselves."""
import sys

from harnesslib import result as r
from harnesslib import spec, strictjson, validate

problems = []
for value in (float("nan"), float("inf"), 10 ** 400):
    try:
        spec.gate_fields({"id": "999-probe", "owns": [], "gate": {"argv": ["/usr/bin/true"], "timeout_s": value}},
                         "<in-memory spec>")
        problems.append(f"spec.gate_fields accepted timeout_s {str(value)[:12]}")
    except spec.SpecError as exc:
        if "finite number above 0" not in str(exc):
            problems.append(f"timeout_s {str(value)[:12]}: {exc}")
for value in (float("nan"), float("inf")):
    checker = validate.Checker({"defs": {}})
    checker.check(value, {"type": "number", "minimum": 0, "maximum": 100}, "$", validate.Label())
    if not any(f.rule == "finite" for f in checker.findings):
        problems.append(f"the rule engine gave no 'finite' finding for {value}")
try:
    strictjson.dumps({"pct": float("nan")})
    problems.append("strictjson.dumps wrote NaN")
except ValueError:
    pass
if problems:
    print("FAIL module: " + "; ".join(problems))
    sys.exit(r.FAIL)
print("PASS module: in memory, timeout_s NaN, infinity and 10**400 are refused, the engine flags NaN and "
      "infinity as 'finite', and strictjson will not write NaN")
sys.exit(r.PASS)
