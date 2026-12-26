"""The build steps pyproject.toml cannot say: pack the controls into the package.

`harness selftest` in an installed copy runs the controls from `harnesslib/controls.zip`
(harnesslib/controls.py says why a wheel cannot carry `fixtures/` as it is). A build from the
repository packs `fixtures/` afresh, and stops if git does not track something in there. A source
distribution carries the archive and not the folder, so a wheel built from it uses that archive, once
every byte in it has been checked. An editable install runs from the sources, so nothing is packed.
Everything else is in pyproject.toml.
"""
import os
import shutil
import subprocess
import sys

from setuptools import setup
from setuptools.command.build_py import build_py
from setuptools.command.sdist import sdist

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from harnesslib import controls  # noqa: E402  (standard library only)

FIXTURES = os.path.join(HERE, "fixtures")
CAME_WITH = os.path.join(HERE, "harnesslib", controls.ARCHIVE_NAME)


def stop(why: str) -> None:
    raise SystemExit(f"ERROR build: {why}")


def untracked() -> list:
    """What is in fixtures/ and not in git, ignored files too. Empty when this is no clone, or git cannot say."""
    if not os.path.lexists(os.path.join(HERE, ".git")):
        return []
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")}
    try:
        p = subprocess.run(["git", "-C", HERE, "ls-files", "-z", "--others", "--", "fixtures"], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError:
        return []
    return [os.fsdecode(n) for n in p.stdout.split(b"\0") if n] if p.returncode == 0 else []


def check_sources() -> bool:
    """Whether the controls come from fixtures/ (True) or from the archive that came with the sources. Stops if neither will do."""
    if os.path.isdir(FIXTURES):
        extra = untracked()
        if extra:
            stop(f"{len(extra)} file(s) in fixtures/ are not in git and would be packed as controls: "
                 f"{', '.join(repr(n) for n in extra[:3])}. Remove them, or `git add` them")
        return True
    if not os.path.isfile(CAME_WITH):
        stop("no fixtures/ folder to pack and no harnesslib/controls.zip that came with the sources; "
             "`harness selftest` would have no controls in the installed copy")
    try:
        controls.read(CAME_WITH)
    except controls.Refused as exc:
        stop(f"the harnesslib/controls.zip that came with the sources is refused: {exc}")
    return False


def pack(package_dir: str) -> None:
    out = os.path.join(package_dir, controls.ARCHIVE_NAME)
    os.makedirs(package_dir, exist_ok=True)
    if not check_sources():
        if os.path.lexists(out):  # one an earlier build left, or a hard link to the very file to copy
            os.unlink(out)
        shutil.copyfile(CAME_WITH, out)
        return
    try:
        controls.build(FIXTURES, out)
    except controls.Refused as exc:
        stop(f"fixtures/ cannot be packed: {exc}")


class BuildPy(build_py):
    def run(self) -> None:
        super().run()
        if getattr(self, "editable_mode", False):
            check_sources()
        else:
            pack(os.path.join(self.build_lib, "harnesslib"))


class SDist(sdist):
    def make_release_tree(self, base_dir: str, files: list) -> None:
        super().make_release_tree(base_dir, files)
        pack(os.path.join(base_dir, "harnesslib"))


setup(cmdclass={"build_py": BuildPy, "sdist": SDist})
