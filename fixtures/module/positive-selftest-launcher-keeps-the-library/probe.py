"""The launcher and the probes of an installed copy, with a package beside it that has a standard module's name."""
import os
import subprocess
import sys

from harnesslib import selftest

site = os.path.join(os.getcwd(), "site")
os.makedirs(site)
os.symlink(selftest.PACKAGE_DIR, os.path.join(site, "harnesslib"))
with open(os.path.join(site, "argparse.py"), "w", encoding="utf-8") as fh:
    fh.write("raise ImportError('the package beside it was read, not the standard library')\n")
with open("launcher.py", "w", encoding="utf-8") as fh:
    fh.write(selftest.LAUNCHER.format(import_dir=site))
env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
p = subprocess.run([sys.executable, "launcher.py", "gate", "--help"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
if p.returncode != 0:
    print(f"FAIL module: the launcher: {p.stdout.decode('utf-8', 'replace').strip().splitlines()[-1][:200]}")
    sys.exit(1)

seen = {}
real_run = subprocess.run


def spy(argv: list, **more: object) -> object:
    seen.update(more["env"])
    return real_run([sys.executable, "-c", ""], stdout=subprocess.PIPE, stderr=subprocess.PIPE)


os.environ.pop("PYTHONPATH", None)
selftest.subprocess.run = spy
for place, wanted in (("the checkout", selftest.HARNESS_DIR), ("the package's archive", None)):
    seen.clear()
    selftest.CONTROLS_FROM = place
    folder = os.path.join(os.getcwd(), place.split()[-1])
    os.makedirs(folder)
    selftest.run_module(folder, folder)
    if seen.get("PYTHONPATH") != wanted:
        print(f"FAIL module: a probe of {place} gets PYTHONPATH {seen.get('PYTHONPATH')!r}")
        sys.exit(1)
print("PASS module: what lies beside an installed copy does not hide the standard library")
