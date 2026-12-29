"""The build steps pyproject.toml cannot say: pack the controls into the package.

`harness selftest` in an installed copy runs the controls from `harnesslib/controls.zip`
(harnesslib/controls.py says why a wheel cannot carry `fixtures/` as it is). A build from the
repository packs `fixtures/` afresh, and stops if what is in there is not what git tracks, or if git
cannot be started to say. A source
distribution carries the archive and not the folder, so a wheel built from it uses that archive, once
every byte in it has been checked. An editable install runs from the sources, so nothing is packed.
Everything else is in pyproject.toml.
"""
import os
import shutil
import subprocess
import sys
from typing import List, Optional, Tuple

from setuptools import setup
from setuptools.command.build_py import build_py
from setuptools.command.sdist import sdist

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from harnesslib import controls  # noqa: E402  (standard library only)

FIXTURES = os.path.join(HERE, "fixtures")
CAME_WITH = os.path.join(HERE, "harnesslib", controls.ARCHIVE_NAME)
LEFTOVERS = {".DS_Store", "Thumbs.db", "__pycache__", ".git"}  # never a control; looked for where git cannot be asked, too


def stop(why: str) -> None:
    raise SystemExit(f"ERROR build: {why}")


def tracked() -> Optional[List[str]]:
    """The files git tracks in fixtures/, by their path from there. None when this is no clone.

    Stops when git cannot be started or will not say: a clone's fixtures/ is packed only when it can
    be held against what git tracks.
    """
    if not os.path.lexists(os.path.join(HERE, ".git")):
        return None
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")}
    try:
        p = subprocess.run(["git", "-C", HERE, "ls-files", "-z", "--", "fixtures"], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as exc:  # no git on the PATH, as in a slim container image
        stop(f"this is a clone and git cannot be started ({exc.strerror or exc}), so the build cannot tell what belongs "
             "in fixtures/. Put git on the PATH, or build from a copy without .git")
    if p.returncode != 0:  # a clone that belongs to somebody else, for one: a folder mounted into a container
        said = (p.stderr.decode("utf-8", "replace").strip().splitlines() or [f"exit {p.returncode}"])[0]
        stop(f"git cannot say what it tracks in fixtures/ ({said[:200]}). Put that right, or build from a copy without .git")
    return [os.fsdecode(n)[len("fixtures/"):] for n in p.stdout.split(b"\0") if n]


def leftovers() -> List[str]:
    return sorted(os.path.relpath(os.path.join(here, n), HERE) for here, dirs, files in os.walk(FIXTURES)
                  for n in dirs + files if n in LEFTOVERS)


def some(names: List[str]) -> str:
    return ", ".join(repr(n) for n in names[:3])


def not_what_git_tracks(extra: List[str], gone: List[str]) -> None:
    """Stops if fixtures/ holds a file git does not track, or lacks one it does."""
    if extra:
        stop(f"{len(extra)} file(s) in fixtures/ are not in git and would be packed as controls: "
             f"{some(['fixtures/' + n for n in extra])}. Remove them, or `git add` them")
    if gone:
        stop(f"{len(gone)} control file(s) git tracks are missing from fixtures/: {some(['fixtures/' + n for n in gone])}. "
             "Bring them back with `git restore fixtures` (in a sparse checkout, take fixtures/ in whole), or `git rm` them")


def check_sources() -> Tuple[bool, Optional[List[str]]]:
    """Whether the controls come from fixtures/ (True) or from the archive that came with the sources,
    and what git tracks in fixtures/ (None when this is no clone). Stops if neither will do."""
    listed = tracked()
    if os.path.isdir(FIXTURES):
        if listed is not None:
            try:
                not_what_git_tracks(*controls.not_as_listed(FIXTURES, listed))
            except controls.Refused as exc:
                stop(f"fixtures/ cannot be packed: {exc}")
        left = leftovers()
        if left:
            stop(f"{len(left)} leftover(s) in fixtures/ would be packed as controls: {some(left)}. Remove them")
        return True, listed
    if listed:  # a clone whose controls were never written out; an archive an earlier build left is not theirs
        stop(f"git tracks {len(listed)} control file(s) and fixtures/ is not there. Bring it back with "
             "`git restore fixtures` (in a sparse checkout, take fixtures/ in whole)")
    if not os.path.isfile(CAME_WITH):
        stop("no fixtures/ folder to pack and no harnesslib/controls.zip that came with the sources; "
             "`harness selftest` would have no controls in the installed copy")
    try:
        controls.read(CAME_WITH)
    except controls.Refused as exc:
        stop(f"the harnesslib/controls.zip that came with the sources is refused: {exc}")
    return False, None


def pack(package_dir: str) -> None:
    out = os.path.join(package_dir, controls.ARCHIVE_NAME)
    os.makedirs(package_dir, exist_ok=True)
    from_folder, listed = check_sources()
    if not from_folder:
        if os.path.lexists(out):  # one an earlier build left, or a hard link to the very file to copy
            os.unlink(out)
        shutil.copyfile(CAME_WITH, out)
        return
    try:
        controls.build(FIXTURES, out, listed)  # held against git's list once more: these are the entries that are packed
    except controls.NotAsListed as exc:
        not_what_git_tracks(exc.extra, exc.gone)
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
