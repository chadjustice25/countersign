"""RV-4: when the output is cut, the first line kept is dropped only if it is a fragment.

A result line exactly as long as the cap, or ending exactly at the cut, is whole and is kept;
one that starts before the cut is a fragment and is dropped."""
import io
import sys
import time

from harnesslib import gate
from harnesslib import result as r

CAP = 4096
problems = []


def run(data: bytes, chunk: int):
    class S(io.BytesIO):
        def read1(self, n: int = -1) -> bytes:
            return self.read(min(n, chunk))
    c = gate.Capture(S(data), CAP)
    c.run()
    return c.lines()


def receipt(size: int) -> bytes:
    head = b"PASS fixture: "
    return head + b"x" * (size - len(head) - 1) + b"\n"


for chunk in (1, 7, 4096, gate.READ_CHUNK):
    for size in (CAP - 1, CAP):  # whole result lines at, and one byte inside, the cut
        lines = run(b"detail line\n" + receipt(size), chunk)
        verdict = gate.judge(0, lines, [], "fixture", time.monotonic(), "000-fixture").code
        if verdict != r.PASS or not lines or not lines[-1].startswith("PASS fixture: "):
            problems.append(f"result line of {size} bytes, reads of {chunk}: verdict {verdict}, {len(lines)} line(s)")
    lines = run(b"y" * 100 + b"\n" + b"partial " * 600 + b"\nPASS fixture: ok\n", chunk)  # a real fragment
    if any(line.startswith("y") for line in lines) or lines[-1] != "PASS fixture: ok" or len(lines) != 1:
        problems.append(f"fragment, reads of {chunk}: kept {[line[:20] for line in lines]}")
if problems:
    print("FAIL module: " + "; ".join(problems))
    sys.exit(r.FAIL)
print("PASS module: a whole first line at the cut is kept and a fragment is dropped, for reads of 1 to 65536 bytes")
sys.exit(r.PASS)
