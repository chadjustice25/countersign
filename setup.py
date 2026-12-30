"""The build steps pyproject.toml cannot say: pack the controls into the package, and check the package.

`harness selftest` in an installed copy runs the controls from `harnesslib/controls.zip`
(harnesslib/controls.py says why a wheel cannot carry `fixtures/` as it is). A build from the
repository packs `fixtures/` afresh, and stops if what is in there is not what git tracks, or if git
cannot be started to say. A source distribution carries the archive and not the folder, so a wheel
built from it uses that archive, once every byte in it has been checked. An editable install runs
from the sources, so nothing is packed.

What is packed on the way is not what counts: setuptools copies it more than once before a package
is made. So the finished wheel or source distribution is opened again and held against the sources
(`differs`), and it reaches the output folder only when it is what a pack made now would give and
holds nothing else that would be installed or built from.

A build writes in three places: a folder it makes for itself and removes, the project's own
`countersign.egg-info/` (as setuptools does, and only while that is a plain folder of the files
setuptools writes there), and the folder a frontend names, where the checked package or the
metadata is put in one step and nothing else is replaced. To keep that true it runs one command at
a time, takes the commands and options a build frontend gives (`TAKEN`) and refuses every other
one, from the command line or a configuration file: each of them is a road to staging in, building
from or installing into a folder that is the person's.

This file and pyproject.toml are the build's own instructions, and an edit to either is an edit to
the build. What pyproject.toml could add that the checks here do not look for (files installed
outside the package, another command class) is refused all the same (`Checked.as_this_file_knows_it`).
Everything else is in pyproject.toml.
"""
import contextlib
import os
import pathlib
import shutil
import sys
import tarfile
import tempfile
import zipfile
from typing import Callable, List, Optional, Tuple

from setuptools import Distribution, setup
from setuptools.command.build_py import build_py
from setuptools.command.dist_info import dist_info
from setuptools.command.sdist import sdist

from setuptools.command.bdist_wheel import bdist_wheel  # setuptools 70.1 on: pyproject.toml asks for it

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from harnesslib import controls  # noqa: E402  (standard library only)

FIXTURES = os.path.join(HERE, "fixtures")
CAME_WITH = os.path.join(HERE, "harnesslib", controls.ARCHIVE_NAME)
LEFTOVERS = {".DS_Store", "Thumbs.db", "__pycache__", ".git"}  # never a control; looked for where git cannot be asked, too
# What a build frontend (pip, build) and a source distribution's own setup.cfg hand a build: the commands that may
# be asked for, and for each the options it may be given (None: any value). Everything else is refused (see Checked).
TAKEN = {
    "bdist_wheel": {"dist_dir": None, "dist_info_dir": None},
    "sdist": {"dist_dir": None, "formats": "gztar"},
    "editable_wheel": {"dist_dir": None, "dist_info_dir": None},
    "dist_info": {"output_dir": None, "keep_egg_info": None},
    "egg_info": {"tag_build": "", "tag_date": "0"},
}
# What setuptools writes in the project's .egg-info folder; a source distribution may carry these and no other file from there.
EGG_INFO = {"PKG-INFO", "SOURCES.txt", "dependency_links.txt", "entry_points.txt", "requires.txt", "top_level.txt"}
# What setuptools writes in a wheel's .dist-info folder (the licence at its top before setuptools 77, in licenses/ since).
DIST_INFO = {"METADATA", "WHEEL", "RECORD", "entry_points.txt", "top_level.txt", "LICENSE", "licenses/LICENSE"}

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
    alike = controls.composed_alike(extra, gone)
    if alike:
        stop(f"{alike} file(s) in fixtures/ have a name that git lists with its letters composed another way "
             f"(on disk: {some(['fixtures/' + n for n in extra])}; in git: {some(['fixtures/' + n for n in gone])}). "
             "They are compared as they are spelt. Build on a disk that keeps names as git lists them")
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
    fresh(os.path.join(package_dir, controls.ARCHIVE_NAME))


def differs(what: str, names: List[str], archive: bytes, top: str, meta: str) -> Optional[str]:
    """Why a finished package is not what the sources give, or None.

    It may hold the package, the one metadata folder setuptools made for it (`meta`), for a source
    distribution the files git tracks, and the archive: nothing else that would be installed or
    built from. Every module of the package must be in it. The archive must be, byte for byte, what
    a pack made now gives: git is asked again and fixtures/ is read again, so what setuptools copied
    in between cannot stand in for it.
    """
    inside = top + "harnesslib/"
    if [n for n in names if not n.startswith(top)]:
        return "it holds files outside its one top folder"
    rest = [n[len(top):] for n in names if not n.startswith(inside) and not n.endswith("/")]
    if what == "wheel":  # pip installs what lies in a wheel's .data folder over the package's own files
        odd = [n for n in rest if not (n.startswith(meta + "/") and n[len(meta) + 1:] in DIST_INFO)]
        if odd:
            return (f"{len(odd)} file(s) in it are neither in harnesslib/ nor what setuptools writes in {meta}/: {some(odd)}. "
                    "Setuptools takes a file beside the sources named like a licence (NOTICE*, COPYING*, AUTHORS*) for one: move such a file away")
        for needed in ("METADATA", "WHEEL", "RECORD"):
            if f"{meta}/{needed}" not in rest:
                return f"it has no {meta}/{needed}, which a wheel must have"
    else:
        carried = [n for n in rest if n.startswith("fixtures/")]  # a wheel built from it packs a fixtures/ it finds, with no git to hold it against
        if carried:
            return (f"{len(carried)} file(s) in it are from fixtures/, which a source distribution must not carry: {some(carried)}. "
                    f"Remove whatever names them to setuptools: a MANIFEST.in, and the {meta}/ folder, where it keeps the "
                    "list of an earlier build and reads it back in")
        everything = tracked("")
        odd = [n for n in rest if everything is not None and n not in everything and n not in ("PKG-INFO", "setup.cfg")
               and not (n.startswith(meta + "/") and n[len(meta) + 1:] in EGG_INFO)]
        if odd:
            return f"{len(odd)} file(s) in it are not in git, nor what setuptools writes: {some(odd)}. Remove them, or `git add` them"
    ours = sorted(n[len(inside):] for n in names if n.startswith(inside) and not n.endswith("/"))
    if controls.ARCHIVE_NAME not in ours:
        return f"it has no harnesslib/{controls.ARCHIVE_NAME}, so `harness selftest` would have no controls in the installed copy"
    known = tracked("harnesslib")
    if known is not None:
        strays = [n for n in ours if n not in known and n != controls.ARCHIVE_NAME]
        if strays:
            return (f"{len(strays)} file(s) in its harnesslib/ are not in git: {some(['harnesslib/' + n for n in strays])}. "
                    "Remove them from harnesslib/, or `git add` them")
    modules = [n for n in known if n.endswith(".py")] if known is not None else sorted(
        os.path.relpath(os.path.join(here, n), os.path.join(HERE, "harnesslib")).replace(os.sep, "/")
        for here, _, files in os.walk(os.path.join(HERE, "harnesslib")) for n in files if n.endswith(".py"))
    lacking = [n for n in modules if n not in ours]
    if lacking or not modules:
        return f"it lacks {len(lacking)} module(s) of harnesslib/: {some(['harnesslib/' + n for n in lacking])}"
    with tempfile.TemporaryDirectory() as tmp:
        fresh(os.path.join(tmp, controls.ARCHIVE_NAME))
        with open(os.path.join(tmp, controls.ARCHIVE_NAME), "rb") as fh:
            wanted = fh.read()
    if archive != wanted:
        return (f"its harnesslib/{controls.ARCHIVE_NAME} is not what a pack of the controls gives now: "
                "the controls changed while this build ran, or it is in there twice. Build again")
    return None


def check_package(what: str, path: str, contents: Callable[[str], Tuple[List[str], bytes]], top: str, meta: str) -> None:
    """Stop unless a finished wheel or source distribution is what the sources give. It still lies in
    the folder this build made for itself: one that differs, or cannot be read or checked (git that
    will not start), goes away with that folder and never reaches the output folder."""
    try:
        why = differs(what, *contents(path), top, meta)
    except (OSError, KeyError, zipfile.BadZipFile, tarfile.TarError) as exc:
        stop(f"the {what} that was built cannot be read back ({exc}), and was not put in the output folder")
    if why:
        stop(f"the {what} that was built is not what the sources give, and was not put in the output folder: {why}")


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


def inside(path: str, folder: str) -> bool:
    return os.path.realpath(path).startswith(os.path.realpath(folder) + os.sep)


def sole(folder: str, ending: str) -> str:
    """The one package setuptools made in a folder of this build's."""
    names = os.listdir(folder)
    if len(names) != 1 or not names[0].endswith(ending):
        stop(f"setuptools made {some(sorted(names)) or 'nothing'} where one {ending} file was expected, so there is no package to check")
    return os.path.join(folder, names[0])


def publish(what: str, made: str, folder: str) -> str:
    """Put a checked package in the output folder under its name, in one step. What lies there under
    that name is replaced and never written through: a link there may lead to a file of the person's."""
    final = os.path.join(folder, os.path.basename(made))
    part = None
    try:
        os.makedirs(folder, exist_ok=True)
        fd, part = tempfile.mkstemp(prefix=".countersign-", suffix=".part", dir=folder)
        with os.fdopen(fd, "wb") as out, open(made, "rb") as fh:
            shutil.copyfileobj(fh, out)
        mask = os.umask(0)
        os.umask(mask)
        os.chmod(part, 0o666 & ~mask)
        os.replace(part, final)
    except OSError as exc:
        if part and os.path.lexists(part):
            os.unlink(part)
        stop(f"the {what} was built and checked, and could not be put at {final}: {exc.strerror or exc}")
    return final


def metadata_folder_is_plain(folder: str) -> None:
    """Stops unless the project's .egg-info folder is a folder of the files setuptools writes there and nothing
    else. Setuptools writes into it on every build, through whatever links it finds, and ships what lies in it."""
    if not os.path.lexists(folder):
        return
    why = "is a link, or no folder" if os.path.islink(folder) or not os.path.isdir(folder) else ""
    for name in ([] if why else sorted(os.listdir(folder))):
        full = os.path.join(folder, name)
        if name not in EGG_INFO or os.path.islink(full) or not os.path.isfile(full) or os.stat(full).st_nlink != 1:
            why = f"holds {name!r}, which is not a plain file that setuptools writes there"
            break
    if why:
        stop(f"{os.path.relpath(folder, HERE)} {why}. Setuptools writes in that folder on every build and ships what "
             "it finds there. Move it away; setuptools makes it anew")


class Checked(Distribution):
    """Takes the commands and options a build frontend gives and refuses the rest, under whatever name
    they are asked for (an alias is resolved before this is asked) and wherever they are set (the
    command line, a setup.cfg, a configuration file of the person's). Then gives the build a folder of
    its own to work in: setuptools stages and builds where its options say, clears those folders and
    installs into them, and the options left to their defaults are the only ones that keep it out of
    folders that are the person's."""
    own: Optional[str] = None  # the folder this run made for itself, while it runs

    def run_commands(self) -> None:
        for command in self.commands:
            if command not in TAKEN:
                stop(f"`{command}` is not a command this build takes. Build a wheel or a source distribution "
                     "(`python -m build`, `pip wheel .`), or install with pip")
        if len(self.commands) != 1:  # a frontend asks for one; with two, the first package is out before the second is checked
            stop(f"one command at a time (asked for: {', '.join(self.commands)}): the output folder is left as it was "
                 "unless everything a run makes is what the sources give")
        for section, given in self.command_options.items():
            for option, (source, value) in (given.items() if section != "aliases" else ()):
                allowed = TAKEN.get(section, {})
                if option not in allowed or allowed[option] not in (None, value):
                    stop(f"this build does not take `{option} = {value}` for `{section}` (from {source}). It takes an output "
                         "folder and nothing else: it works in a folder of its own, so that no other folder is staged in, "
                         "built from or cleared")
        self.as_this_file_knows_it()
        metadata_folder_is_plain(os.path.join(HERE, self.get_name().replace("-", "_") + ".egg-info"))
        self.own = tempfile.mkdtemp(prefix="countersign-build-")
        try:
            self.get_option_dict("build")["build_base"] = ("this build", os.path.join(self.own, "build"))  # a wheel is staged under it too
            super().run_commands()
        finally:
            shutil.rmtree(self.own, ignore_errors=True)  # mkdtemp made it for this run; nothing in it is anybody's
            self.own = None

    def as_this_file_knows_it(self) -> None:
        """Stops if pyproject.toml gives the distribution anything the checks in this file do not look for: files
        that are installed outside the package (their destination can climb out of the staging folder), a package
        taken from another folder, a command class other than this file's."""
        for name in ("py_modules", "data_files", "scripts", "ext_modules", "headers", "libraries", "package_dir"):
            if getattr(self, name, None):
                stop(f"pyproject.toml gives the package `{name}`, which this build does not check. It builds the "
                     "one package harnesslib/ and nothing beside it")
        if list(self.packages or []) != ["harnesslib"] or set(self.package_data or {}) != {"harnesslib"}:
            stop("pyproject.toml names other packages than harnesslib. This build checks the one package "
                 "harnesslib/ and nothing beside it")
        for pattern in self.package_data["harnesslib"]:  # a file is copied to where its pattern says, under the staging folder
            if os.path.isabs(pattern) or ".." in pattern.replace(os.sep, "/").split("/"):
                stop(f"pyproject.toml lists package data at {pattern!r}, which is outside harnesslib/")
        for name, ours in OURS.items():
            if self.cmdclass.get(name) is not ours:
                stop(f"the command `{name}` is not this file's own, so the package it makes would not be checked")

    def folder(self, name: str) -> str:
        """A new folder in the one this run made for itself."""
        if not self.own:
            stop("a package is built through this file's setup() only: it is what gives the build a folder of its own")
        return tempfile.mkdtemp(prefix=name + "-", dir=self.own)


class BuildPy(build_py):
    def run(self) -> None:
        if getattr(self, "editable_mode", False):
            super().run()
            check_sources()
            return
        own = self.distribution.own
        if not own or not inside(self.build_lib, own):
            stop(f"the package would be built in {self.build_lib}, which is not the folder this build made for itself")
        super().run()
        pack(os.path.join(self.build_lib, "harnesslib"))


class DistInfo(dist_info):
    """The metadata alone, for a frontend that asks for it first. Where setuptools makes it, it clears three
    folders by their names, so it is made in the build's own folder and then put in the folder the frontend
    named, where nothing is replaced."""
    def finalize_options(self) -> None:
        if self.output_dir is None:
            stop("`dist_info` is a build frontend's command, and takes the folder to put the metadata in (--output-dir)")
        self.wanted = os.path.abspath(str(self.output_dir))
        self.output_dir = self.distribution.folder("metadata")
        super().finalize_options()

    def run(self) -> None:
        super().run()
        made = str(self.output_dir)
        for name in sorted(os.listdir(made)):
            if os.path.lexists(os.path.join(self.wanted, name)):
                stop(f"the folder named for the metadata, {self.wanted}, holds {name} already, and nothing there is replaced")
        os.makedirs(self.wanted, exist_ok=True)
        for name in sorted(os.listdir(made)):
            shutil.copytree(os.path.join(made, name), os.path.join(self.wanted, name))
        self.output_dir = pathlib.Path(self.wanted)
        self.dist_info_dir = os.path.join(self.wanted, os.path.basename(self.dist_info_dir))


class BdistWheel(bdist_wheel):
    def run(self) -> None:
        dist = self.distribution
        out = dist.folder("out-wheel")
        build = self.get_finalized_command("build")
        for path in (self.bdist_dir, build.build_base, build.build_lib):
            if not inside(path, dist.own):
                stop(f"the wheel would be put together in {path}, which is not the folder this build made for itself")
        wanted, self.dist_dir = self.dist_dir, out
        try:
            super().run()
        finally:
            self.dist_dir = wanted
        made = sole(out, ".whl")
        check_package("wheel", made, in_wheel, "", "-".join(os.path.basename(made).split("-")[:2]) + ".dist-info")
        final = publish("wheel", made, wanted)
        dist.dist_files[:] = [(command, version, final if path == made else path) for command, version, path in dist.dist_files]


class SDist(sdist):
    def run(self) -> None:
        if list(self.formats) != ["gztar"]:
            stop(f"a source distribution is made as .tar.gz only (asked for: {', '.join(self.formats)}); "
                 "that is the one form this build can check")
        super().run()

    def make_release_tree(self, base_dir: str, files: list) -> None:
        super().make_release_tree(base_dir, files)
        pack(os.path.join(base_dir, "harnesslib"))

    def make_distribution(self) -> None:
        dist = self.distribution
        name = dist.get_fullname()
        stage, out = dist.folder("sdist"), dist.folder("out-sdist")
        with getattr(self, "_remove_os_link", contextlib.nullcontext)():  # copies, as setuptools makes them: no link back into the sources
            self.make_release_tree(os.path.join(stage, name), self.filelist.files)
        made = self.make_archive(os.path.join(out, name), "gztar", root_dir=stage, base_dir=name)
        sole(out, ".tar.gz")
        check_package("source distribution", made, in_sdist(name + "/"), name + "/",
                      os.path.basename(self.get_finalized_command("egg_info").egg_info))
        self.archive_files = [publish("source distribution", made, self.dist_dir)]


OURS = {"build_py": BuildPy, "bdist_wheel": BdistWheel, "dist_info": DistInfo, "sdist": SDist}

if __name__ == "__main__":  # a build frontend runs this file under that name; a proof imports it to try its parts
    setup(distclass=Checked, cmdclass=OURS)
