"""A selftest's temporary folders, and those of a child that was killed, are gone when it ends, however it ends."""
import os
import subprocess
import sys
import tempfile

from harnesslib import selftest

LEAVES = "import os, signal, tempfile; tempfile.mkdtemp(); print(tempfile.gettempdir(), flush=True); os.kill(os.getpid(), signal.SIGKILL)"
os.environ["TMPDIR"] = tempfile.tempdir = os.path.realpath(os.getcwd())
before = sorted(os.listdir("."))
wrong = []


def stopped(argv: list) -> int:
    child = subprocess.run([sys.executable, "-c", LEAVES], stdout=subprocess.PIPE).stdout.decode().strip()
    if child != tempfile.gettempdir() or child == caller_folder:
        wrong.append(f"a child's temporary folder is {child!r}")
    if not os.listdir(child):
        wrong.append("the child left nothing, so nothing was tried")
    tempfile.mkdtemp()
    raise KeyboardInterrupt


caller_folder = os.environ["TMPDIR"]
settings = dict(os.environ)
selftest.run_all = stopped
try:
    selftest.main([])
    wrong.append("the interrupt did not come through")
except KeyboardInterrupt:
    pass
left = sorted(set(os.listdir(".")) - set(before))
if left:
    wrong.append(f"{len(left)} folder(s) left behind")
if dict(os.environ) != settings or tempfile.tempdir != settings["TMPDIR"]:
    wrong.append("the caller's settings are not as they were")
if wrong:
    print(f"FAIL module: {'; '.join(wrong)}")
    sys.exit(1)
print("PASS module: what a killed child left goes with the run, and the caller's settings come back")
