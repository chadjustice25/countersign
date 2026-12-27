"""`harness gate` that is stopped takes its gate with it: the gate has a session of its own, and nothing else would end it."""
import os
import signal
import subprocess
import sys
import time

GATE = """#!/bin/sh
echo $$ > "{here}/pid.new"
mv "{here}/pid.new" "{here}/pid"
exec sleep 60
"""
SPEC = """# 000-fixture

```harness-spec
{"spec_version": 1, "id": "000-fixture", "family": "code", "task_type": "fixture", "status": "open",
 "owns": ["owned.txt"], "gate": {"argv": ["@@GATE@@"], "timeout_s": 60}}
```
"""
RUN = "import signal, sys; signal.signal(signal.SIGINT, signal.default_int_handler); from harnesslib import gate; sys.exit(gate.main(sys.argv[1:]))"


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


for name in ("SIGINT", "SIGTERM"):
    here = os.path.join(os.getcwd(), name)
    tree = os.path.join(here, "tree")
    os.makedirs(tree)
    gate, spec, told = os.path.join(here, "gate"), os.path.join(here, "000-fixture.md"), os.path.join(here, "pid")
    with open(gate, "w", encoding="utf-8") as fh:
        fh.write(GATE.format(here=here))
    os.chmod(gate, 0o755)
    with open(spec, "w", encoding="utf-8") as fh:
        fh.write(SPEC.replace("@@GATE@@", gate))
    p = subprocess.Popen([sys.executable, "-c", RUN, spec, "--worktree", tree], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    until = time.monotonic() + 30
    while not os.path.exists(told) and p.poll() is None and time.monotonic() < until:
        time.sleep(0.02)
    if not os.path.exists(told):
        p.kill()
        print(f"ERROR module: the gate never started: {p.communicate()[0].decode('utf-8', 'replace')[-200:]!r}")
        sys.exit(3)
    with open(told, encoding="utf-8") as fh:
        pid = int(fh.read())
    time.sleep(0.2)  # the runner is waiting for the gate by now
    p.send_signal(getattr(signal, name))
    p.communicate(timeout=30)
    until = time.monotonic() + 5
    while alive(pid) and time.monotonic() < until:
        time.sleep(0.02)
    if alive(pid):
        os.killpg(pid, signal.SIGKILL)
        print(f"FAIL module: {name} ended the run and left its gate running")
        sys.exit(1)
    if p.returncode == 0:
        print(f"FAIL module: a run stopped by {name} gave exit 0")
        sys.exit(1)
print("PASS module: a gate ends with the run that is stopped, by Ctrl-C and by SIGTERM")
