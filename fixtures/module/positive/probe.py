"""RV-5: a running capture never holds much more than its cap, on either stream.

The gate-runner control checks what is shown; this one checks what is held while the output
streams in, so a capture that stopped evicting (and held all of it, I11) fails here."""
import os
import sys

from harnesslib import gate
from harnesslib import result as r

CAP, TOTAL = 4096, 2 * 1024 * 1024
HELD_CAP = CAP if os.path.basename(os.path.dirname(os.path.abspath(__file__))) == "positive" else 10 ** 9
LIMIT = CAP + gate.READ_CHUNK  # the cap plus at most one read


class Stream:
    def __init__(self) -> None:
        self.sent, self.most, self.capture = 0, 0, None

    def read1(self, n: int) -> bytes:
        self.most = max(self.most, self.capture.held)
        if self.sent >= TOTAL:
            return b""
        chunk = (b"filler line %07d\n" % self.sent)[: min(n, TOTAL - self.sent)]
        chunk = chunk * max(1, min(n, TOTAL - self.sent) // len(chunk))
        self.sent += len(chunk)
        return chunk

    read = read1


worst = []
for name in ("stdout", "stderr"):
    stream = Stream()
    capture = gate.Capture(stream, HELD_CAP)  # the negative case's capture keeps everything
    stream.capture = capture
    capture.run()
    worst.append((name, stream.most, capture.total))
bad = [w for w in worst if w[1] > LIMIT or w[2] < TOTAL]
for name, most, total in worst:
    print(f"{name}: {total} bytes read, at most {most} held (limit {LIMIT})")
if bad:
    print(f"FAIL module: the capture held more than its cap plus one read: {bad}")
    sys.exit(r.FAIL)
print(f"PASS module: capture held at most {max(w[1] for w in worst)} bytes of {TOTAL} on each stream (cap {CAP})")
sys.exit(r.PASS)
