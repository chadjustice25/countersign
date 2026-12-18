"""`harness selftest <group>` for a group that does not exist is ERROR, not a PASS on no controls."""
import contextlib
import io
import sys

from harnesslib import result as r
from harnesslib import selftest

err = io.StringIO()
with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
    code = selftest.run_all(["no-such-group"])
said = err.getvalue()
if code != r.ERROR or "no group named 'no-such-group'" not in said:
    print(f"FAIL module: an unknown group gave exit {code}: {said.strip()[:200]}")
    sys.exit(r.FAIL)
print("PASS module: the selftest refuses a group it does not have")
sys.exit(r.PASS)
