"""The build steps pyproject.toml cannot say: pack the controls into the package, and check the package.

`harness selftest` in an installed copy runs the controls from `harnesslib/controls.zip`
(harnesslib/controls.py says why a wheel cannot carry `fixtures/` as it is). A build from the
repository packs `fixtures/` afresh, and stops if what is in there is not what git tracks, or if git
cannot be started to say. A source distribution carries the archive and not the folder, so a wheel
built from it uses that archive, once every byte in it has been checked. An editable install runs
from the sources, so nothing is packed.

What is packed on the way is not what counts: setuptools copies it more than once before a package
is made, and has options that leave the packing out. So the finished wheel or source distribution is
opened again and held against the sources (`check_package`), and removed if it is not what a pack
made now would give. Commands that make or install a package this file cannot check are refused.
Everything else is in pyproject.toml.
"""
import os
import shutil
import sys
import tarfile
import tempfile
import zipfile
from typing import Callable, List, Optional, Tuple

from setuptools import setup
from setuptools.command.build_py import build_py
from setuptools.command.sdist import sdist

try:
    from setuptools.command.bdist_wheel import bdist_wheel
except ImportError:  # setuptools before 70.1 takes it from the wheel package
    from wheel.bdist_wheel import bdist_wheel

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from harnesslib import controls  # noqa: E402  (standard library only)

FIXTURES = os.path.join(HERE, "fixtures")
CAME_WITH = os.path.join(HERE, "harnesslib", controls.ARCHIVE_NAME)
LEFTOVERS = {".DS_Store", "Thumbs.db", "__pycache__", ".git"}  # never a control; looked for where git cannot be asked, too
# They make or install a package by a road that does not end in check_package.
UNCHECKED = {"bdist", "bdist_dumb", "bdist_egg", "bdist_rpm", "install", "install_lib"}


def stop(why: str) -> None:
    raise SystemExit(f"ERROR build: {why}")


def tracked(folder: str = "fixtures") -> Optional[List[str]]:
    """The files git tracks in a folder of the repository, by their path from there. None when this is
    no clone. Stops when git cannot be started or will not say."""
    try:
        return controls.git_tracks(HERE, folder)
    except controls.Refused as exc:
        stop(str(exc))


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
    if listed is not None:  # a clone's controls come from fixtures/ and nowhere else; an archive lying here is not theirs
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


def fresh(out: str) -> None:
    """Write at `out` the controls archive a package built now has to carry."""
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


def pack(package_dir: str) -> None:
    os.makedirs(package_dir, exist_ok=True)
    for name in os.listdir(package_dir):
        if name.startswith(".controls-"):  # what a build that was killed while it packed left behind
            os.unlink(os.path.join(package_dir, name))
    fresh(os.path.join(package_dir, controls.ARCHIVE_NAME))


def check_package(what: str, path: str, names: List[str], read: Callable[[str], bytes], top: str) -> None:
    """Hold a finished wheel or source distribution against the sources; remove it and stop if it differs.

    Its harnesslib/ may hold only files git tracks there, and the archive. The archive must be, byte
    for byte, what a pack made now gives: git is asked again and fixtures/ is read again, so what
    setuptools copied in between, or was told to leave out, cannot stand in for it.
    """
    def refuse(why: str) -> None:
        os.unlink(path)
        stop(f"the {what} that was built is not what the sources give, and was removed: {why}")

    inside = top + "harnesslib/"
    ours = sorted(n[len(inside):] for n in names if n.startswith(inside) and not n.endswith("/"))
    if controls.ARCHIVE_NAME not in ours:
        refuse(f"it has no harnesslib/{controls.ARCHIVE_NAME}, so `harness selftest` would have no controls in the installed copy")
    known = tracked("harnesslib")
    if known is not None:
        strays = [n for n in ours if n not in known and n != controls.ARCHIVE_NAME]
        if strays:
            refuse(f"{len(strays)} file(s) in its harnesslib/ are not in git: {some(['harnesslib/' + n for n in strays])}. "
                   "Remove them from harnesslib/ and build/, or `git add` them")
    with tempfile.TemporaryDirectory() as tmp:
        fresh(os.path.join(tmp, controls.ARCHIVE_NAME))
        with open(os.path.join(tmp, controls.ARCHIVE_NAME), "rb") as fh:
            wanted = fh.read()
    if read(inside + controls.ARCHIVE_NAME) != wanted:
        refuse(f"its harnesslib/{controls.ARCHIVE_NAME} is not what a pack of the controls gives now. An earlier build's "
               "copy was used, or the controls changed while this one ran. Remove build/ and build again, without --skip-build")


class BuildPy(build_py):
    def run(self) -> None:
        super().run()
        if getattr(self, "editable_mode", False):
            check_sources()
        else:
            pack(os.path.join(self.build_lib, "harnesslib"))


class BdistWheel(bdist_wheel):
    def run(self) -> None:
        if os.path.isdir(self.bdist_dir):  # an earlier build's staging folder: its files would be taken for this build's
            shutil.rmtree(self.bdist_dir)
        super().run()
        made = [f for command, _, f in getattr(self.distribution, "dist_files", []) if command == "bdist_wheel"]
        if not made:
            stop("a wheel was built and setuptools does not say where, so it cannot be checked")
        with zipfile.ZipFile(made[-1]) as zf:
            names, members = zf.namelist(), {n: zf.read(n) for n in zf.namelist() if n.startswith("harnesslib/" + controls.ARCHIVE_NAME)}
        check_package("wheel", made[-1], names, lambda n: members.get(n, b""), "")


class SDist(sdist):
    def make_release_tree(self, base_dir: str, files: list) -> None:
        if os.path.isdir(base_dir):  # an earlier build's staging folder, as above
            shutil.rmtree(base_dir)
        super().make_release_tree(base_dir, files)
        pack(os.path.join(base_dir, "harnesslib"))

    def make_distribution(self) -> None:
        super().make_distribution()
        top = self.distribution.get_fullname() + "/"
        for made in self.get_archive_files():
            with tarfile.open(made) as tar:
                names = [m.name for m in tar.getmembers() if not m.isdir()]
                member = top + "harnesslib/" + controls.ARCHIVE_NAME
                archive = tar.extractfile(member).read() if member in names else b""
            check_package("source distribution", made, names, lambda n: archive, top)


if UNCHECKED.intersection(sys.argv[1:]):
    stop(f"`{sorted(UNCHECKED.intersection(sys.argv[1:]))[0]}` makes or installs a package this build cannot check. "
         "Build a wheel or a source distribution (`python -m build`, `pip wheel .`), or install with pip")

setup(cmdclass={"build_py": BuildPy, "bdist_wheel": BdistWheel, "sdist": SDist})
