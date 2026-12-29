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
made now would give, or if it holds anything else that would be installed or built from. Commands
that make or install a package this file cannot check are refused. Nothing of the person's is
removed to make a build work: a staging folder an earlier build left is theirs to remove.
Everything else is in pyproject.toml.
"""
import os
import shutil
import sys
import tarfile
import tempfile
import zipfile
from typing import Callable, List, Optional, Tuple

from setuptools import Distribution, setup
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
# They make or install a package by a road that does not end in check_package (see Checked).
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
    if listed is None and os.path.isdir(FIXTURES) and os.path.lexists(CAME_WITH):
        stop("these sources have both a fixtures/ folder and a harnesslib/controls.zip, and no git to say which holds "
             "the controls. A source distribution carries the archive only, and a copy of the repository the folder only")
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


def differs(what: str, names: List[str], archive: bytes, top: str) -> Optional[str]:
    """Why a finished package is not what the sources give, or None.

    It may hold its metadata, files git tracks, and the archive: nothing else that would be installed
    or built from. The archive must be, byte for byte, what a pack made now gives: git is asked again
    and fixtures/ is read again, so what setuptools copied in between, or was told to leave out,
    cannot stand in for it.
    """
    inside = top + "harnesslib/"
    if [n for n in names if not n.startswith(top)]:
        return "it holds files outside its one top folder"
    rest = [n[len(top):] for n in names if not n.startswith(inside) and not n.endswith("/")]
    if what == "wheel":  # pip installs what lies in a wheel's .data folder over the package's own files
        odd = [n for n in rest if not n.split("/")[0].endswith(".dist-info")]
        if odd:
            return f"{len(odd)} file(s) in it are neither in harnesslib/ nor its metadata: {some(odd)}. Remove build/ and build again"
    else:  # a wheel built from it packs a fixtures/ it finds, and has no git to hold it against
        everything = tracked("")
        odd = [n for n in rest if n.startswith("fixtures/") or (
            everything is not None and n not in everything and n not in ("PKG-INFO", "setup.cfg")
            and not n.split("/")[0].endswith(".egg-info"))]
        if odd:
            return (f"{len(odd)} file(s) in it are from fixtures/, which it must not carry, or are not in git: {some(odd)}. "
                    f"Remove {top.rstrip('/')}/ if an earlier build left it, and whatever names such files to setuptools")
    ours = sorted(n[len(inside):] for n in names if n.startswith(inside) and not n.endswith("/"))
    if controls.ARCHIVE_NAME not in ours:
        return f"it has no harnesslib/{controls.ARCHIVE_NAME}, so `harness selftest` would have no controls in the installed copy"
    known = tracked("harnesslib")
    if known is not None:
        strays = [n for n in ours if n not in known and n != controls.ARCHIVE_NAME]
        if strays:
            return (f"{len(strays)} file(s) in its harnesslib/ are not in git: {some(['harnesslib/' + n for n in strays])}. "
                    "Remove them from harnesslib/ and build/, or `git add` them")
    with tempfile.TemporaryDirectory() as tmp:
        fresh(os.path.join(tmp, controls.ARCHIVE_NAME))
        with open(os.path.join(tmp, controls.ARCHIVE_NAME), "rb") as fh:
            wanted = fh.read()
    if archive != wanted:
        return (f"its harnesslib/{controls.ARCHIVE_NAME} is not what a pack of the controls gives now. An earlier build's "
                "copy was used (a staging folder it left, or --skip-build), or the controls changed while this one ran. "
                "Remove build/ and build again, without --skip-build")
    return None


def check_package(what: str, path: str, contents: Callable[[str], Tuple[List[str], bytes]], top: str) -> None:
    """Hold a finished wheel or source distribution against the sources; remove it and stop if it
    differs, and remove it too if the question cannot be answered (git that will not start, a
    package that cannot be read): a package nobody could check is not left for somebody to install."""
    try:
        why = differs(what, *contents(path), top)
    except BaseException:
        if os.path.lexists(path):
            os.unlink(path)
        raise
    if why:
        os.unlink(path)
        stop(f"the {what} that was built is not what the sources give, and was removed: {why}")


def in_wheel(path: str) -> Tuple[List[str], bytes]:
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        member = "harnesslib/" + controls.ARCHIVE_NAME
        return names, zf.read(member) if names.count(member) == 1 else b""  # twice in one zip: which one is installed is the reader's choice


def in_sdist(top: str) -> Callable[[str], Tuple[List[str], bytes]]:
    def contents(path: str) -> Tuple[List[str], bytes]:
        with tarfile.open(path, "r:gz") as tar:
            names = [m.name for m in tar.getmembers() if not m.isdir()]
            member = top + "harnesslib/" + controls.ARCHIVE_NAME
            return names, tar.extractfile(member).read() if names.count(member) == 1 else b""
    return contents


class Checked(Distribution):
    """Refuses the commands that make or install a package by a road that does not end in
    check_package, under whatever name they are run: an alias is resolved before this is asked."""
    building_a_wheel = False

    def run_command(self, command: str) -> None:
        if command in UNCHECKED and not (self.building_a_wheel and command in ("install", "install_lib")):
            stop(f"`{command}` makes or installs a package this build cannot check. Build a wheel or a source "
                 "distribution (`python -m build`, `pip wheel .`), or install with pip")
        super().run_command(command)


class BuildPy(build_py):
    def run(self) -> None:
        super().run()
        if getattr(self, "editable_mode", False):
            check_sources()
        else:
            pack(os.path.join(self.build_lib, "harnesslib"))


def not_ours(folder: str, what: str) -> None:
    """Stops if a folder this build would stage a package in is there already. Setuptools copies into
    it without clearing it and removes it afterwards, so what it holds would ship, and then be lost."""
    if os.path.lexists(folder) and (os.path.islink(folder) or not os.path.isdir(folder) or os.listdir(folder)):
        stop(f"the folder the {what} is put together in, {os.path.relpath(folder, HERE)}, is there already and is not empty. "
             "If an earlier build left it, remove it (for a wheel, `rm -r build`); this build removes no folder it did not make")


class BdistWheel(bdist_wheel):
    def run(self) -> None:
        not_ours(self.bdist_dir, "wheel")
        before = len(getattr(self.distribution, "dist_files", []))
        self.distribution.building_a_wheel = True  # a wheel is staged by `install` into a folder of its own
        try:
            super().run()
        finally:
            self.distribution.building_a_wheel = False
        made = [f for command, _, f in self.distribution.dist_files[before:] if command == "bdist_wheel"]
        if not made:
            stop("a wheel was built and setuptools does not say where, so it cannot be checked")
        for wheel in made:
            check_package("wheel", wheel, in_wheel, "")


class SDist(sdist):
    def run(self) -> None:
        if list(self.formats) != ["gztar"]:
            stop(f"a source distribution is made as .tar.gz only (asked for: {', '.join(self.formats)}); "
                 "that is the one form this build can check")
        super().run()

    def make_release_tree(self, base_dir: str, files: list) -> None:
        not_ours(base_dir, "source distribution")
        super().make_release_tree(base_dir, files)
        pack(os.path.join(base_dir, "harnesslib"))

    def make_distribution(self) -> None:
        super().make_distribution()
        for made in self.get_archive_files():
            check_package("source distribution", made, in_sdist(self.distribution.get_fullname() + "/"), self.distribution.get_fullname() + "/")


setup(distclass=Checked, cmdclass={"build_py": BuildPy, "bdist_wheel": BdistWheel, "sdist": SDist})
