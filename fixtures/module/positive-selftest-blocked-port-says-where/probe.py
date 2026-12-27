"""With no local port to open, `harness selftest` is ERROR, and that line too says where the controls came from."""
import contextlib
import io
import sys

from harnesslib import result as r
from harnesslib import selftest

err = io.StringIO()
selftest.loopback_blocked = lambda: "Operation not permitted"
with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()), selftest.controls_here():
    came_from = selftest.CONTROLS_FROM
    code = selftest.run_controls(["log"])
said = err.getvalue().strip()
if code != r.ERROR or not said.startswith("ERROR selftest: cannot open a local port") or came_from not in said or not said.endswith("outside it"):
    print(f"FAIL module: exit {code}: {said[:300]}")
    sys.exit(r.FAIL)
print("PASS module: with no local port the selftest is ERROR and says where its controls came from")
sys.exit(r.PASS)
