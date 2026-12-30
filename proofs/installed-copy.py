#!/usr/bin/env python3
"""An installed copy runs the same controls as the checkout, with the same verdicts.

From a copy of this checkout's files the package is built three ways: a wheel straight from the
tree, a source distribution, and a wheel from that source distribution. The check passes when

- all three carry the same controls archive, byte for byte, and it is the archive the tree's
  fixtures/ packs today;
- the two wheels are the same, file for file, and hold exactly harnesslib/ as the tree has it,
  plus the archive;
- the source distribution carries the archive and not fixtures/;
- the wheel that came by way of the source distribution, installed into a fresh environment,
  runs `harness selftest` with the same controls and the same verdicts as `bin/harness selftest`
  here, and says its controls came from the package's archive. It runs inside another git
  repository, with the temporary folder in there too and GIT_DIR set as a hook sets it, writes
  nothing to its error stream, and leaves the installed files and that repository as they were
  and the temporary folder empty, also when it is stopped halfway, at the start or while a control
  of its own has the controls unpacked a second time;
- an editable install builds from either kind of source and packs nothing;
- a build stops with one plain line when git does not track a file in fixtures/, when one it tracks
  is gone or was left out by a sparse checkout (one group, or all of fixtures/ beside an archive an
  earlier build left), when git cannot read its index or cannot be started in a clone, when a leftover lies
  in there and the sources are no clone, when
  fixtures/ cannot be packed, and when the archive that came with the sources is damaged or missing, though
  an earlier build left one;
- a build takes an output folder and no other option: each option and command that would send
  setuptools into another folder is refused (to skip the build step, to keep or name a staging
  folder, to build or install elsewhere, another form of source distribution, an install mode that
  clears a folder), from the command line, an alias, a setup.cfg and a configuration file named in
  the environment, and every file in the project and in the folders named is as it was;
- a build works in a folder of its own: in a project full of earlier builds' leavings (an old
  archive in the package folder and behind a link in build/lib, a second archive where pip would
  unpack it over the first, another project's metadata, a folder named as a staging folder is) the
  packages carry the fresh archive and none of the leavings, the project is as it was but for its
  .egg-info folder, and nothing is left in the temporary folder, also after a build that stopped;
- a package reaches the output folder only when it is what the sources give: with a module git
  does not track, part of fixtures/ or a metadata folder's note in a source distribution, or a file
  outside the package in a wheel, the build stops and the output folder is as it was, an earlier
  package in it included; over a symbolic or a hard link at the package's name the package is put
  there whole and the file the link led to is as it was;
- a build makes one package a run, and trusts setup.py and pyproject.toml and nothing else: two
  commands in one run stop it; the metadata alone, as a frontend asks for it, is made in the
  build's own folder and put in the folder named, where nothing is replaced; a project metadata
  folder that is a link, or holds a link, a hard link or a file setuptools does not write, stops
  the build before setuptools writes there; a wheel's metadata folder holds the files setuptools
  writes and no other; and a pyproject.toml that adds files installed outside the package, a second
  package, package data outside the package or another command class stops it;
- the last check itself, asked about a wheel and a source distribution changed in one thing each
  (the archive twice, one byte of it changed, an earlier one, none; a module gone; a stray module;
  another metadata folder; a second archive in a wheel's data; a control or an untracked file in a
  source distribution; a file outside the top folder), names that thing, and calls the unchanged
  package the same; a file that arrives in fixtures/ between the look and the pack stops the pack;
- a linked worktree and a clone git tracks no controls in are clones; a leftover git tracks is a
  leftover; and what the environment and git's settings say does not change what the build asks git
  about: an index or a repository named there, a file tracked under the folder's name in other
  letter case with git told to ignore case, a file-system monitor to run, a trace file to write.

It does not start on a checkout whose own build would stop for what git says of fixtures/. Its own
git commands run only in the copies it makes: every variable of git's is dropped from the
environment, the person's and the machine's git settings are left out, a repository is made from no
template and must keep its history in its own folder, hooks and git's own upkeep are off, and each
command that can change a repository first asks git which one it is in. It asks git what belongs in fixtures/
through the function the build asks with.

Needs the network once, to fetch setuptools into the build environment; the install itself is
offline. Run from the repository's root: python3 proofs/installed-copy.py
"""
import fnmatch
import glob
import hashlib
import io
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import warnings
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP_ONLY = (".git", "build", "dist", "*.egg-info", ".venv")  # what a build or a person leaves at the top of a checkout
HOOK = "import sys; from setuptools import build_meta as b; print(getattr(b, sys.argv[1])(sys.argv[2]))"
problems = []

sys.path.insert(0, REPO)
from harnesslib import controls  # noqa: E402  (standard library only)


def left_out(folder: str, names: list) -> list:
    """What the copy leaves out: a checkout's own leftovers at the top, byte-code caches, and an archive built earlier."""
    out = [n for n in names if n == "__pycache__"]
    if os.path.abspath(folder) == REPO:
        out += [n for n in names if any(fnmatch.fnmatch(n, pattern) for pattern in TOP_ONLY)]
    if os.path.abspath(folder) == os.path.join(REPO, "harnesslib"):
        out += [n for n in names if n == "controls.zip"]
    return out


def step(ok: bool, text: str) -> bool:
    print(f"{'ok  ' if ok else 'BAD '} {text}", flush=True)
    if not ok:
        problems.append(text)
    return ok


# The proof's own repositories: no hook of anybody's runs in them, and git's upkeep, which runs on after a command and
# removes files while a folder is being copied, stays off.
QUIET_GIT = ("-c", "core.hooksPath=" + os.devnull, "-c", "maintenance.auto=false", "-c", "gc.auto=0")


def clean_env(**more: str) -> dict:
    """The caller's environment without what would send Python or git elsewhere, or hand git settings (a hooks
    folder, a folder to trust); `more` is set after that."""
    dropped = ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")  # and all of git's: where a repository is, its settings, its template
    kept = {k: v for k, v in os.environ.items() if k not in dropped and not k.startswith("GIT_")}
    return dict(kept, **{"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", **more})  # nor the person's own settings: a template, a hooks folder


def run(argv: list, cwd: str, **env: str) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=cwd, env=clean_env(**env), stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def must(argv: list, cwd: str) -> str:
    p = run(argv, cwd)
    if p.returncode != 0:
        print(f"ERROR installed-copy: {' '.join(argv[-3:])[:120]} gave exit {p.returncode}: "
              f"{(p.stderr.decode('utf-8', 'replace').strip().splitlines() or ['no output'])[-1][:200]}")
        sys.exit(3)
    return p.stdout.decode("utf-8", "replace")


def git_new(folder: str) -> None:
    """Make the folder a repository of the proof's own. Where it lands is the folder: nothing in the environment says otherwise."""
    must(["git", *QUIET_GIT, "init", "-q", "--template="], folder)  # no template: one can send the new repository's objects elsewhere
    common = os.path.realpath(os.path.join(folder, git_in(folder, "rev-parse", "--git-common-dir").strip()))
    if common != os.path.realpath(os.path.join(folder, ".git")):
        print(f"ERROR installed-copy: the repository made in {os.path.basename(folder)}/ keeps its history elsewhere; nothing was committed")
        sys.exit(3)


def git_in(folder: str, *argv: str) -> str:
    """Run git in a repository this proof made, and only there: these commands stage, commit and thin a checkout,
    and one that only looks can still write the index anew."""
    top = run(["git", "rev-parse", "--show-toplevel"], folder)
    if top.returncode != 0 or os.path.realpath(top.stdout.decode("utf-8", "replace").strip()) != os.path.realpath(folder):
        print(f"ERROR installed-copy: git would not work on the proof's own copy in {os.path.basename(folder)}/ but on "
              "another repository; nothing was changed there")
        sys.exit(3)
    return must(["git", *QUIET_GIT, *argv], folder)


def venv(path: str) -> str:
    must([sys.executable, "-m", "venv", path], REPO)
    return os.path.join(path, "bin", "python")


def tree_of(folder: str) -> dict:
    """Every file under a folder, by its path from there, as its bytes; byte-code caches left out."""
    found = {}
    for here, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            full = os.path.join(here, name)
            with open(full, "rb") as fh:
                found[os.path.relpath(full, folder).replace(os.sep, "/")] = fh.read()
    return found


def refused_build(builder: str, source: str, out: str, why: str, label: str, **env: str) -> None:
    """The build must stop with its own ERROR line, saying why, and no traceback."""
    os.makedirs(out)
    p = run([builder, "-c", HOOK, "build_wheel", out], source, **env)
    said = p.stderr.decode("utf-8", "replace")
    line = next((x for x in said.splitlines() if x.startswith("ERROR build:")), "no ERROR line")
    step(p.returncode != 0 and why in line and "Traceback" not in said and not os.listdir(out),
         f"{label}: the build stops: {line[:170]}")


def refused_setup(builder: str, source: str, out: str, argv: list, why: str, label: str, **env: str) -> None:
    """A build started through setup.py's own commands must stop, saying why, and leave no package."""
    os.makedirs(out)
    p = run([builder, "setup.py", "-q", *argv], source, **env)
    said = p.stderr.decode("utf-8", "replace")
    line = next((x for x in said.splitlines() if x.startswith("ERROR build:")), "no ERROR line")
    step(p.returncode != 0 and why in line and "Traceback" not in said and not os.listdir(out),
         f"{label}: the build stops: {line[:170]}")


PROBE = ("import importlib.util, sys\n"
         "spec = importlib.util.spec_from_file_location('build_script', 'setup.py')\n"
         "m = importlib.util.module_from_spec(spec)\nspec.loader.exec_module(m)\n")
# What the build's last check says of a package, asked of the function itself.
DIFFERS = PROBE + ("kind, path, top, meta = sys.argv[1:5]\n"
                   "print(m.differs(kind, *(m.in_wheel if kind == 'wheel' else m.in_sdist(top))(path), top, meta) or 'the same')\n")
# What the build says of a name the disk gives in another composition than git lists it.
COMPOSED = PROBE + "m.not_what_git_tracks(['cafe\\u0301.txt'], ['caf\\u00e9.txt'])\n"
# A file that arrives in fixtures/ after the build has looked there and before it packs.
LATE = PROBE + ("look = m.check_sources\ndef late():\n    got = look()\n    open(sys.argv[1], 'w').close()\n    return got\n"
                "m.check_sources = late\nm.fresh(sys.argv[2])\n")


def finished_packages(tmp: str, builder: str, whole: str, archive_name: str) -> None:
    """The build takes nothing that would send it into a folder of somebody's, works in a folder of its own, and puts
    a package in the output folder only when the package itself is what the sources give."""
    def copy(name: str) -> str:
        made = shutil.copytree(whole, os.path.join(tmp, name), symlinks=True)
        git_in(made, "update-index", "-q", "--refresh")
        return made

    def old_archive(folder: str) -> str:
        os.makedirs(folder, exist_ok=True)
        controls.build(os.path.join(whole, "fixtures", "module"), os.path.join(folder, archive_name))  # whole, and not this tree's
        return os.path.join(folder, archive_name)

    def out(name: str) -> str:
        return os.path.join(tmp, "out-" + name)

    def put(path: str, data: bytes) -> str:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
        return path

    def beside(tree: str) -> dict:
        """Every file and link of a tree, but its repository, the metadata folder setuptools keeps in the sources, and byte-code caches."""
        found = {}
        for here, dirs, files in os.walk(tree):
            dirs[:] = [d for d in dirs if d != "__pycache__" and not (here == tree and d in (".git", egg_info))]
            for entry in dirs + files:
                full = os.path.join(here, entry)
                if os.path.islink(full):
                    found[os.path.relpath(full, tree)] = b"a link to " + os.fsencode(os.readlink(full))
                elif os.path.isfile(full):
                    with open(full, "rb") as fh:
                        found[os.path.relpath(full, tree)] = fh.read()
        return found

    def built(source: str, name: str, hook: str = "build_wheel", **env: str) -> str:
        """Build through a frontend's hook: the package's path, or "" when no package came of it."""
        os.makedirs(out(name), exist_ok=True)
        p = run([builder, "-c", HOOK, hook, out(name)], source, **env)
        said = p.stdout.decode("utf-8", "replace").split()
        made = os.path.join(out(name), said[-1]) if p.returncode == 0 and said else ""
        return made if os.path.isfile(made) else ""

    def carried(package: str) -> bytes:
        if package.endswith(".whl"):
            with zipfile.ZipFile(package) as zf:
                return zf.read("harnesslib/" + archive_name)
        with tarfile.open(package) as tar:
            return tar.extractfile(f"{full_name}/harnesslib/{archive_name}").read()

    def changed(package: str, name: str, add: dict = {}, drop: tuple = (), twice: str = "", swap: dict = {}) -> str:
        """A copy of a package with files added, dropped, given other bytes, or put in a second time."""
        made = os.path.join(tmp, "changed-" + name + (".whl" if package.endswith(".whl") else ".tar.gz"))
        if package.endswith(".whl"):
            with zipfile.ZipFile(package) as zf:
                members = [(n, zf.read(n)) for n in zf.namelist()]
        else:
            with tarfile.open(package) as tar:
                members = [(m.name, tar.extractfile(m).read()) for m in tar.getmembers() if m.isfile()]
        members = [(n, swap.get(n, data)) for n, data in members if n not in drop]
        members += [(n, data) for n, data in members if n == twice] + sorted(add.items())
        if package.endswith(".whl"):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # zipfile says so when a name goes in twice; that is the point
                with zipfile.ZipFile(made, "w") as zf:
                    for n, data in members:
                        zf.writestr(n, data)
        else:
            with tarfile.open(made, "w:gz") as tar:
                for n, data in members:
                    info = tarfile.TarInfo(n)
                    info.size = len(data)
                    tar.addfile(info, io.BytesIO(data))
        return made

    with open(os.path.join(whole, "pyproject.toml"), encoding="utf-8") as fh:
        project = fh.read()
    name, version = (re.search(rf'^{key} = "([^"]+)"', project, re.M).group(1) for key in ("name", "version"))
    full_name, egg_info, dist_info = f"{name}-{version}", f"{name}.egg-info", f"{name}-{version}.dist-info"
    wheel_name, sdist_name = full_name + "-py3-none-any.whl", full_name + ".tar.gz"
    os.makedirs(os.path.join(tmp, "fresh-archive"))
    controls.build(os.path.join(whole, "fixtures"), os.path.join(tmp, "fresh-archive", archive_name))
    with open(os.path.join(tmp, "fresh-archive", archive_name), "rb") as fh:
        fresh = fh.read()
    with open(old_archive(os.path.join(tmp, "old-archive")), "rb") as fh:
        old = fh.read()

    # 1. Options and commands that send setuptools into other folders: it stages in them, builds from them, installs
    # into them and clears them. Each is refused, from the command line or a configuration file, and nothing is touched.
    roads = copy("roads")
    put(os.path.join(roads, "notes", "valuable"), b"not the build's")
    put(os.path.join(roads, "notes", f"{full_name}-py{sys.version_info[0]}.{sys.version_info[1]}.egg-info", "valuable"), b"not the build's")
    put(os.path.join(roads, "stage", "valuable"), b"not the build's")
    for folder in (dist_info, egg_info + ".__bkp__"):  # the names setuptools clears where it makes the metadata alone
        put(os.path.join(roads, folder, "valuable"), b"not the build's")
        put(os.path.join(roads, "notes", folder, "valuable"), b"not the build's")
    old_archive(os.path.join(roads, "build", "lib", "harnesslib"))
    before = beside(roads)
    takes_no = "this build does not take `"
    for n, (argv, why, label) in enumerate((
            (["bdist_wheel", "--skip-build"], takes_no + "skip_build", "a wheel told to skip the build step, over an earlier build's archive"),
            (["bdist_wheel", "--keep-temp"], takes_no + "keep_temp", "a wheel told to keep its staging folder"),
            (["bdist_wheel", "--bdist-dir", "notes"], takes_no + "bdist_dir", "a wheel told to stage in a folder that holds somebody's file"),
            (["bdist_wheel", "--bdist-dir", "notes/new/.."], takes_no + "bdist_dir", "the same folder, named by way of one that is not there"),
            (["bdist_wheel", "--skip-build", "--bdist-dir", "stage/."], takes_no, "a staging folder that cannot be removed, and no build step"),
            (["bdist_wheel", "--plat-name", "any"], takes_no + "plat_name", "a wheel given an option that only names it"),
            (["build_py", "--build-lib", ".", "bdist_wheel"], "`build_py` is not a command this build takes", "the modules built into the sources' own folder"),
            (["build", "--build-base", "notes", "bdist_wheel"], "`build` is not a command this build takes", "the build step sent to somebody's folder"),
            (["bdist_wheel", "--dist-dir", "OUT", "install_lib", "--install-dir", "notes"], "`install_lib` is not a command this build takes", "a wheel, then an install into somebody's folder"),
            (["sdist", "--formats=zip"], takes_no + "formats = zip", "a source distribution asked for as zip"),
            (["sdist", "--formats=gztar,zip"], takes_no + "formats = gztar,zip", "a source distribution asked for as gztar,zip"),
            (["sdist", "--keep-temp"], takes_no + "keep_temp", "a source distribution told to keep its staging folder"),
            (["egg_info", "--egg-base", "notes"], takes_no + "egg_base", "the metadata folder sent to somebody's folder"),
            (["egg_info", "--tag-build", "x"], takes_no + "tag_build = x", "a version tag other than a source distribution's own"),
            (["editable_wheel", "--mode", "strict"], takes_no + "mode", "an editable install in the mode that clears a folder under build/"),
            (["dist_info", "--keep-egg-info"], "takes the folder to put the metadata in", "the metadata alone, with no folder named for it"),
            (["dist_info", "--output-dir", "notes", "--keep-egg-info"], "already, and nothing there is replaced",
             "the metadata alone, for a folder that holds folders of those names"),
            (["bdist_wheel", "--dist-dir", "OUT", "sdist", "--dist-dir", "OUT"], "one command at a time", "a wheel and a source distribution in one run"))):
        argv = argv if "OUT" in argv or "egg_info" in argv or "dist_info" in argv else [*argv, "--dist-dir", "OUT"]
        refused_setup(builder, roads, out(f"road-{n}"), [out(f"road-{n}") if arg == "OUT" else arg for arg in argv], why, label)
    for command in ("bdist", "bdist_dumb", "bdist_egg", "bdist_rpm", "install", "install_lib", "build", "build_py"):
        refused_setup(builder, roads, out("command-" + command), [command],
                      f"`{command}` is not a command this build takes", f"the command {command}")
    for n, (config, argv, why, label) in enumerate((
            (b"[aliases]\nlegacy = bdist_egg\n", ["legacy"], "`bdist_egg` is not a command this build takes", "bdist_egg under another name, from an alias"),
            (b"[aliases]\nquick = bdist_wheel --skip-build\n", ["quick"], takes_no + "skip_build", "an alias that adds an option"),
            (b"[install_egg_info]\ninstall_dir = notes\n", ["bdist_wheel"], takes_no + "install_dir", "setup.cfg sending the staged metadata to somebody's folder"),
            (b"[build]\nbuild_base = notes\n", ["bdist_wheel"], takes_no + "build_base", "setup.cfg sending the build step to somebody's folder"),
            (b"[options]\npy_modules = setup\n", ["bdist_wheel"], takes_no + "py_modules", "setup.cfg adding a module to the package"),
            (b"[global]\nverbose = 0\n", ["bdist_wheel"], takes_no + "verbose", "setup.cfg with settings for every command"))):
        put(os.path.join(roads, "setup.cfg"), config)
        refused_setup(builder, roads, out(f"config-{n}"), [*argv, "--dist-dir", out(f"config-{n}")], why, label)
    os.unlink(os.path.join(roads, "setup.cfg"))
    refused_build(builder, roads, out("config-theirs"), takes_no + "bdist_dir", "a configuration file of the person's, named in the environment",
                  DIST_EXTRA_CONFIG=put(os.path.join(tmp, "theirs.cfg"), b"[bdist_wheel]\nbdist_dir = notes\n"))
    step(beside(roads) == before, "and every file in the sources, build/, notes/ and stage/ is as it was")

    # 2. A project full of what earlier builds and the person left: none of it is used, shipped or touched. An
    # earlier build's archive in the package folder and behind a link in build/lib, a second archive where pip would
    # unpack it over the first, another project's metadata, half-written archives, a folder named as a source
    # distribution's staging folder is named, a note in the package folder.
    littered = copy("littered")
    shutil.rmtree(os.path.join(littered, "build"), ignore_errors=True)  # the proof's own copy: it is littered afresh below
    old_archive(os.path.join(littered, "harnesslib"))
    put(os.path.join(littered, "harnesslib", ".controls-notes"), b"not the build's")
    os.makedirs(os.path.join(littered, "build", "lib"))
    os.symlink(os.path.join("..", "..", "harnesslib"), os.path.join(littered, "build", "lib", "harnesslib"))
    old_archive(os.path.join(littered, "build", "lib", full_name + ".data", "purelib", "harnesslib"))
    put(os.path.join(littered, "build", "lib", "other.dist-info", "notes.txt"), b"not the build's")
    put(os.path.join(littered, "build", "bdist.any", "wheel", "harnesslib", ".controls-half"), b"what a killed build was writing")
    put(os.path.join(littered, full_name, "valuable"), b"not the build's")
    put(os.path.join(littered, "dist", wheel_name), b"an earlier package")
    before, top_before = beside(littered), set(os.listdir(littered))
    scratch = os.path.join(tmp, "build-temp")
    os.mkdir(scratch)
    wheel = built(littered, "littered-wheel", TMPDIR=scratch)
    sdist = built(littered, "littered-sdist", "build_sdist", TMPDIR=scratch)
    step(bool(wheel) and bool(sdist) and carried(wheel) == fresh and carried(sdist) == fresh,
         "a wheel and a source distribution built in a project full of earlier builds' leavings carry the fresh archive")
    if wheel and sdist:
        with zipfile.ZipFile(wheel) as zf, tarfile.open(sdist) as tar:
            inside = zf.namelist() + tar.getnames()
        step(not [n for n in inside if ".data/" in n or "other.dist-info" in n or ".controls-" in n or n.endswith("valuable")],
             "and hold none of the leavings")
    step(beside(littered) == before and set(os.listdir(littered)) - top_before <= {egg_info},
         f"and the project is as it was, but for {egg_info}/: no build/, staging or output folder was made or changed in it")
    step(not os.listdir(scratch), "and nothing of the two builds is left in the temporary folder")
    asked = os.path.join(tmp, "metadata-asked")
    os.mkdir(asked)
    first = run([builder, "-c", HOOK, "prepare_metadata_for_build_wheel", asked], littered, TMPDIR=scratch)
    step(first.returncode == 0 and os.path.isfile(os.path.join(asked, dist_info, "METADATA")) and beside(littered) == before
         and not os.listdir(scratch), "the metadata alone, as a frontend asks for it, is put in the folder it names, and the project is as it was")
    metadata = tree_of(asked)
    again = run([builder, "-c", HOOK, "prepare_metadata_for_build_wheel", asked], littered)
    step(again.returncode != 0 and "nothing there is replaced" in again.stderr.decode("utf-8", "replace") and tree_of(asked) == metadata,
         "asked for a second time into the same folder, it stops and what is there stays")

    # 3. The package is checked where it was built, and put in the output folder afterwards.
    stray = copy("stray")
    put(os.path.join(stray, "harnesslib", "stray.py"), b"x = 1\n")
    refused_build(builder, stray, out("stray-wheel"), "are not in git: 'harnesslib/stray.py'", "a wheel with a module git does not track", TMPDIR=scratch)
    refused_setup(builder, stray, out("stray-sdist"), ["sdist", "--dist-dir", out("stray-sdist")],
                  "are not in git: 'harnesslib/stray.py'", "a source distribution with a module git does not track", TMPDIR=scratch)
    step(not os.listdir(scratch), "and nothing of the two stopped builds is left in the temporary folder")
    put(os.path.join(out("stray-earlier"), wheel_name), b"an earlier package")
    stopped = run([builder, "setup.py", "-q", "bdist_wheel", "--dist-dir", out("stray-earlier")], stray).returncode != 0
    step(stopped and tree_of(out("stray-earlier")) == {wheel_name: b"an earlier package"},
         "a stopped build leaves an earlier package in the output folder as it was, and puts nothing beside it")
    for n, (manifest, note, why, label) in enumerate((
            (b"recursive-include fixtures/module *.json\n", "", "from fixtures/, which a source distribution must not carry",
             "a source distribution told to carry part of fixtures/"),
            (b"graft other.egg-info\n", "other.egg-info", "are not in git, nor what setuptools writes: 'other.egg-info/notes.txt'",
             "a source distribution told to carry another project's metadata folder"),
            (b"", egg_info, "holds 'notes.txt', which is not a plain file that setuptools writes there",
             "a note in the project's own metadata folder, which setuptools carries whole"))):
        named = copy(f"named-{n}")  # one each: setuptools reads the file list an earlier build wrote back in
        if manifest:
            put(os.path.join(named, "MANIFEST.in"), manifest)
            git_in(named, "add", "MANIFEST.in")
        if note:
            put(os.path.join(named, note, "notes.txt"), b"not the build's")
        refused_setup(builder, named, out(f"named-{n}"), ["sdist", "--dist-dir", out(f"named-{n}")], why, label)
    step(os.path.isfile(os.path.join(named, egg_info, "notes.txt")), "and the note stays")
    refused_build(builder, named, out("named-wheel"), "holds 'notes.txt', which is not a plain file that setuptools writes there",
                  "the same note, and a wheel")
    # Setuptools writes into that folder through whatever links lie there.
    elsewhere, mine = os.path.join(tmp, "elsewhere"), put(os.path.join(tmp, "mine", "text"), b"not the build's")
    os.mkdir(elsewhere)
    os.link(mine, os.path.join(elsewhere, "entry_points.txt"))
    linked = copy("linked-metadata")
    os.symlink(elsewhere, os.path.join(linked, egg_info))
    refused_build(builder, linked, out("metadata-link"), "is a link, or no folder", "the project's metadata folder as a link to a folder elsewhere")
    os.unlink(os.path.join(linked, egg_info))
    os.mkdir(os.path.join(linked, egg_info))
    os.link(mine, os.path.join(linked, egg_info, "entry_points.txt"))
    refused_build(builder, linked, out("metadata-hard-link"), "holds 'entry_points.txt', which is not a plain file",
                  "a file in the project's metadata folder that is a hard link to a file elsewhere")
    os.unlink(os.path.join(linked, egg_info, "entry_points.txt"))
    alone = put(os.path.join(tmp, "alone", "text"), b"not the build's")  # a file with one name: the count of names does not give it away
    os.symlink(alone, os.path.join(linked, egg_info, "entry_points.txt"))
    refused_build(builder, linked, out("metadata-file-link"), "holds 'entry_points.txt', which is not a plain file",
                  "a file in the project's metadata folder that is a symbolic link to a file elsewhere")
    step(tree_of(elsewhere) == {"entry_points.txt": b"not the build's"} and tree_of(os.path.dirname(mine)) == {"text": b"not the build's"}
         and tree_of(os.path.dirname(alone)) == {"text": b"not the build's"}, "and the folder and the files the links led to are as they were")
    # What a wheel's metadata folder may hold: a file beside the sources that setuptools takes for a licence, and
    # what lies in a folder of prepared metadata.
    licence = copy("licence")
    put(os.path.join(licence, "NOTICE-private"), b"not the build's")
    refused_build(builder, licence, out("licence"), f"nor what setuptools writes in {dist_info}/: '{dist_info}/licenses/NOTICE-private'",
                  "a file git does not track that setuptools takes for a licence")
    os.unlink(os.path.join(licence, "NOTICE-private"))
    put(os.path.join(tmp, "prepared", "mine"), b"not the build's")
    refused_setup(builder, licence, out("prepared"), ["bdist_wheel", "--dist-info-dir", os.path.join(tmp, "prepared"), "--dist-dir", out("prepared")],
                  f"nor what setuptools writes in {dist_info}/: '{dist_info}/mine'", "prepared metadata that holds somebody's file and no METADATA")
    # pyproject.toml is the build's own, and an edit to it is an edit to the build. What it could add that the
    # last check does not look for is refused all the same.
    for n, (added, why, label) in enumerate((
            ('\n[tool.setuptools.data-files]\n"../../../../../../personal" = ["README.md"]\n', "pyproject.toml gives the package `data_files`",
             "pyproject.toml with a file to install outside the package, at a place that climbs out of the staging folder"),
            ('\n[tool.setuptools.cmdclass]\nbdist_wheel = "setuptools.command.bdist_wheel.bdist_wheel"\n', "is not this file's own",
             "pyproject.toml naming another command class"))):
        edited = copy(f"edited-{n}")
        put(os.path.join(edited, "pyproject.toml"), project.encode() + added.encode())
        refused_build(builder, edited, out(f"edited-{n}"), why, label)
    for n, (old, new, why, label) in enumerate((
            ('packages = ["harnesslib"]', 'packages = ["harnesslib", "proofs"]', "names other packages than harnesslib", "pyproject.toml naming a second package"),
            ('    "controls.zip",\n', '    "controls.zip",\n    "../../../../../../personal/README.md",\n', "lists package data at '../../../../../../personal/README.md'",
             "pyproject.toml listing package data at a place that climbs out of the staging folder"))):
        widened = copy(f"widened-{n}")
        step(project.count(old) == 1, f"(pyproject.toml has the line this case changes: {old.strip()})")
        put(os.path.join(widened, "pyproject.toml"), project.replace(old, new).encode())
        refused_build(builder, widened, out(f"widened-{n}"), why, label)

    # What lies in the output folder under the package's name is replaced, never written through: a link there
    # leads to a file of the person's.
    plain = copy("plain")
    for first, second in (("symbolic", "hard"), ("hard", "symbolic")):
        folder, mine = out("links-" + first), os.path.join(tmp, "mine-" + first)
        os.makedirs(folder)
        for kind, package in ((first, wheel_name), (second, sdist_name)):
            put(os.path.join(mine, package), b"not the build's")
            (os.symlink if kind == "symbolic" else os.link)(os.path.join(mine, package), os.path.join(folder, package))
        ran = all(run([builder, "setup.py", "-q", command, "--dist-dir", folder], plain).returncode == 0 for command in ("bdist_wheel", "sdist"))
        made = [os.path.join(folder, package) for package in (wheel_name, sdist_name)]
        step(ran and sorted(os.listdir(folder)) == sorted([wheel_name, sdist_name])
             and all(not os.path.islink(p) and os.stat(p).st_nlink == 1 and carried(p) == fresh for p in made)
             and tree_of(mine) == {wheel_name: b"not the build's", sdist_name: b"not the build's"},
             f"over a {first} link at the wheel's name and a {second} link at the source distribution's: both packages are "
             "put there whole, and the files the links led to are as they were")

    # The last check itself, asked about packages that differ from a good one in one thing each.
    good_wheel, good_sdist = built(plain, "plain-wheel"), built(plain, "plain-sdist", "build_sdist")
    if not step(bool(good_wheel) and bool(good_sdist), "a wheel and a source distribution to change, one thing at a time"):
        return
    spoilt = bytearray(fresh)
    spoilt[len(spoilt) // 2] ^= 1
    member, top = "harnesslib/" + archive_name, full_name + "/"
    not_fresh = "is not what a pack of the controls gives now"
    for package, kind, at, meta, cases in (
            (good_wheel, "wheel", "", dist_info, (
                ("as it was built", {}, "the same"),
                ("with the archive in it twice", {"twice": member}, not_fresh),
                ("with one byte of the archive changed", {"swap": {member: bytes(spoilt)}}, not_fresh),
                ("with an earlier build's archive", {"swap": {member: old}}, not_fresh),
                ("without the archive", {"drop": (member,)}, f"it has no {member}"),
                ("without one module", {"drop": ("harnesslib/cli.py",)}, "it lacks 1 module(s) of harnesslib/: 'harnesslib/cli.py'"),
                ("with a module git does not track", {"add": {"harnesslib/stray.py": b"x = 1\n"}}, "are not in git: 'harnesslib/stray.py'"),
                ("with another project's metadata folder", {"add": {"other.dist-info/notes.txt": b"x"}}, "neither in harnesslib/ nor what setuptools writes in"),
                ("with a second archive where pip unpacks data over the package", {"add": {f"{full_name}.data/purelib/{member}": old}}, "neither in harnesslib/ nor what setuptools writes in"),
                ("with a module beside the package", {"add": {"stray.py": b"x = 1\n"}}, "neither in harnesslib/ nor what setuptools writes in"),
                ("with somebody's file in its metadata folder", {"add": {f"{dist_info}/mine": b"x"}}, f"nor what setuptools writes in {dist_info}/: '{dist_info}/mine'"),
                ("without its METADATA", {"drop": (f"{dist_info}/METADATA",)}, f"it has no {dist_info}/METADATA"))),
            (good_sdist, "source distribution", top, egg_info, (
                ("as it was built", {}, "the same"),
                ("with the archive in it twice", {"twice": top + member}, not_fresh),
                ("with one byte of the archive changed", {"swap": {top + member: bytes(spoilt)}}, not_fresh),
                ("without one module", {"drop": (top + "harnesslib/cli.py",)}, "it lacks 1 module(s) of harnesslib/: 'harnesslib/cli.py'"),
                ("with a control from fixtures/", {"add": {top + "fixtures/module/x/expect.json": b"{}"}}, "from fixtures/, which a source distribution must not carry"),
                ("with a file git does not track", {"add": {top + "notes.txt": b"x"}}, "are not in git, nor what setuptools writes: 'notes.txt'"),
                ("with another project's metadata folder", {"add": {top + "other.egg-info/PKG-INFO": b"x"}}, "are not in git, nor what setuptools writes: 'other.egg-info/PKG-INFO'"),
                ("with a note in its own metadata folder", {"add": {f"{top}{egg_info}/notes.txt": b"x"}}, f"are not in git, nor what setuptools writes: '{egg_info}/notes.txt'"),
                ("with a file outside its top folder", {"add": {"elsewhere/notes.txt": b"x"}}, "outside its one top folder")))):
        for n, (label, change, why) in enumerate(cases):
            p = run([builder, "-c", DIFFERS, kind, changed(package, f"{kind.split()[0]}-{n}", **change), at, meta], plain)
            said = (p.stdout.decode("utf-8", "replace").strip().splitlines() or ["no answer"])[-1]
            step(p.returncode == 0 and why in said, f"the last check, of a {kind} {label}: {said[:110]}")

    said = run([builder, "-c", COMPOSED], plain).stderr.decode("utf-8", "replace")
    step("with its letters composed another way" in said and "git add" not in said,
         "a name the disk gives in another composition than git lists it: the build says so, and does not say to add it")
    # A file that comes into fixtures/ after the build has looked and before it packs: the entries that are packed
    # are held against git's list once more, so nothing is written.
    late = copy("late")
    p = run([builder, "-c", LATE, os.path.join(late, "fixtures", "module", "late.txt"), os.path.join(tmp, "late-" + archive_name)], late)
    step(p.returncode != 0 and "not in git" in p.stderr.decode("utf-8", "replace") and not os.path.lexists(os.path.join(tmp, "late-" + archive_name)),
         "a file that arrives in fixtures/ between the look and the pack: the pack stops and writes no archive")

    # 4. What the caller's environment and the person's git settings say does not change what the build asks git, and
    # no program of theirs is run to answer it.
    astray = copy("astray")
    put(os.path.join(astray, "fixtures", "module", "stray.txt"), b"x")
    other = shutil.copytree(astray, os.path.join(tmp, "other"), symlinks=True)
    git_in(other, "update-index", "-q", "--refresh")
    git_in(other, "add", "fixtures/module/stray.txt")
    shutil.copyfile(os.path.join(other, ".git", "index"), os.path.join(tmp, "other-index"))
    refused_build(builder, astray, out("astray-index"), "not in git", "an index named in the environment, which tracks a stray file",
                  GIT_INDEX_FILE=os.path.join(tmp, "other-index"))
    refused_build(builder, astray, out("astray-dir"), "not in git", "a repository named in the environment, which tracks a stray file",
                  GIT_DIR=os.path.join(other, ".git"))
    # Git tracks Fixtures/…/extra.txt and the disk has fixtures/…/extra.txt. Told to match paths without regard to
    # case, git would list the one for the other.
    cased = copy("cased")
    put(os.path.join(cased, "fixtures", "module", "extra.txt"), b"x")
    blob = git_in(cased, "hash-object", "-w", "fixtures/module/extra.txt").strip()
    git_in(cased, "update-index", "--add", "--cacheinfo", f"100644,{blob},Fixtures/module/extra.txt")
    refused_build(builder, cased, out("cased"), "not in git", "a file git tracks under the folder's name in other letter case, and git told to ignore case",
                  GIT_ICASE_PATHSPECS="1")
    # A file-system monitor is a program git runs before it reads its index; a trace is a file git writes.
    watched = copy("watched")
    marker, trace = os.path.join(tmp, "monitor-ran"), os.path.join(tmp, "git-trace")
    monitor = put(os.path.join(tmp, "monitor.sh"), f"#!/bin/sh\necho ran >> '{marker}'\n".encode())
    os.chmod(monitor, 0o755)
    with open(os.path.join(watched, ".git", "config"), "a", encoding="utf-8") as fh:  # after the proof's own commands there: they would run it
        fh.write(f'[core]\n\tfsmonitor = "{monitor}"\n')
    wheel = built(watched, "watched", GIT_TRACE2_EVENT=trace, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.fsmonitor", GIT_CONFIG_VALUE_0=monitor)
    step(bool(wheel) and not os.path.lexists(marker) and not os.path.lexists(trace),
         "a file-system monitor named in the repository's settings and in the environment, and a trace file asked for: "
         "the build runs no monitor and git writes no trace")


def bad_builds(tmp: str, builder: str, tree: str, unpacked: str, archive_name: str) -> None:
    """The editable install from both kinds of source, and the builds that must not end in a package."""
    def copy(of: str, name: str) -> str:
        shutil.copytree(of, os.path.join(tmp, name), symlinks=True, ignore=shutil.ignore_patterns("build", "*.egg-info"))
        return os.path.join(tmp, name)

    for label, of in (("the tree", tree), ("an unpacked source distribution", unpacked)):
        out = os.path.join(tmp, "editable-" + label.split()[-1])
        os.mkdir(out)
        wheel = os.path.join(out, must([builder, "-c", HOOK, "build_editable", out], copy(of, "from-" + label.split()[-1])).split()[-1])
        with zipfile.ZipFile(wheel) as zf:
            step(not any(n.endswith(archive_name) for n in zf.namelist()), f"an editable install from {label} builds, and packs no archive")

    clone = copy(tree, "clone")
    git_new(clone)
    git_in(clone, "add", "-A", "-f")
    # A clone as git made it, built where there is no git to start: nothing says what belongs in fixtures/.
    no_git = os.path.join(tmp, "path-without-git")
    os.mkdir(no_git)
    refused_build(builder, clone, os.path.join(tmp, "out-no-git"), "git cannot be started", "a clone, and no git on the PATH", PATH=no_git)
    # A sparse checkout that leaves one group out. Its files were never written, and git does not call them deleted.
    whole = shutil.copytree(clone, os.path.join(tmp, "whole"), symlinks=True)
    git_in(whole, "-c", "user.name=proof", "-c", "user.email=proof@example.invalid", "-c", "commit.gpgsign=false",
           "commit", "-q", "-m", "the tree")
    sparse = shutil.copytree(whole, os.path.join(tmp, "sparse"), symlinks=True)
    git_in(sparse, "update-index", "-q", "--refresh")
    git_in(sparse, "sparse-checkout", "set", "--no-cone", "/*", "!/fixtures/lint/")
    deleted = git_in(sparse, "ls-files", "--deleted", "--", "fixtures").split()
    step(not os.path.exists(os.path.join(sparse, "fixtures", "lint")) and not deleted,
         f"a sparse checkout leaves fixtures/lint/ out, and git calls {len(deleted)} file(s) deleted")
    refused_build(builder, sparse, os.path.join(tmp, "out-sparse"), "are missing from fixtures/", "a sparse checkout without one group")
    # The same with all of fixtures/ left out, and a whole archive lying where an earlier build leaves one. Git calls
    # the checkout clean; the archive is not this checkout's, and must not be taken for its controls.
    bare = shutil.copytree(sparse, os.path.join(tmp, "bare"), symlinks=True)
    git_in(bare, "update-index", "-q", "--refresh")  # a copy's files have new dates, and git leaves in place what it has not looked at
    git_in(bare, "sparse-checkout", "set", "--no-cone", "/*", "!/fixtures/")
    shutil.copyfile(os.path.join(unpacked, "harnesslib", archive_name), os.path.join(bare, "harnesslib", archive_name))
    dirty = git_in(bare, "status", "--porcelain").split()
    step(not os.path.lexists(os.path.join(bare, "fixtures")) and not dirty,
         f"a sparse checkout leaves all of fixtures/ out, an archive lies there, and git calls {len(dirty)} file(s) changed")
    refused_build(builder, bare, os.path.join(tmp, "out-bare"), "fixtures/ is not there", "a sparse checkout without fixtures/, beside an old archive")
    # The same with the controls taken out of git as well: it tracks none, and that is not "no clone".
    emptied = shutil.copytree(whole, os.path.join(tmp, "emptied"), symlinks=True)
    git_in(emptied, "rm", "-r", "-q", "fixtures")
    shutil.copyfile(os.path.join(unpacked, "harnesslib", archive_name), os.path.join(emptied, "harnesslib", archive_name))
    refused_build(builder, emptied, os.path.join(tmp, "out-emptied"), "fixtures/ is not there", "a clone git tracks no controls in, beside an old archive")
    # A linked worktree: its .git is a file, and it is a clone like any other.
    linked = os.path.join(tmp, "linked")
    git_in(whole, "worktree", "add", "-q", "--detach", linked)
    with open(os.path.join(linked, "fixtures", "module", "stray.txt"), "wb") as fh:
        fh.write(b"x")
    step(os.path.isfile(os.path.join(linked, ".git")), "a linked worktree has a file for its .git")
    refused_build(builder, linked, os.path.join(tmp, "out-linked"), "not in git", "a linked worktree with a file git does not track")
    # A leftover that was added to git by force is tracked, and is a leftover still.
    forced = shutil.copytree(whole, os.path.join(tmp, "forced"), symlinks=True)
    with open(os.path.join(forced, "fixtures", "module", ".DS_Store"), "wb") as fh:
        fh.write(b"x")
    git_in(forced, "add", "-f", "fixtures/module/.DS_Store")
    refused_build(builder, forced, os.path.join(tmp, "out-forced"), "leftover", "a leftover git tracks")
    finished_packages(tmp, builder, whole, archive_name)
    with open(os.path.join(clone, ".gitignore"), "a", encoding="utf-8") as fh:
        fh.write("\n.DS_Store\n")
    with open(os.path.join(clone, "fixtures", "module", ".DS_Store"), "wb") as fh:
        fh.write(b"x")
    refused_build(builder, clone, os.path.join(tmp, "out-untracked"), "not in git", "a file git ignores among the controls")
    # A clone whose index git cannot read, so it cannot say what it tracks. (Git refuses the same way in a clone that
    # belongs to somebody else, as one mounted into a container does; its test setting for that is one of the
    # variables the build drops, so it cannot be staged here.)
    unreadable = shutil.copytree(clone, os.path.join(tmp, "unreadable"), symlinks=True)
    with open(os.path.join(unreadable, ".git", "index"), "wb") as fh:
        fh.write(b"not an index")
    refused_build(builder, unreadable, os.path.join(tmp, "out-unreadable"), "git cannot say", "a clone whose index git cannot read")
    os.unlink(os.path.join(clone, "fixtures", "module", ".DS_Store"))
    shutil.rmtree(os.path.join(clone, "fixtures", "scoreboard"))
    refused_build(builder, clone, os.path.join(tmp, "out-gone"), "are missing from fixtures/", "a group of controls deleted")

    download = copy(tree, "download")
    with open(os.path.join(download, "fixtures", "module", "positive", ".DS_Store"), "wb") as fh:
        fh.write(b"x")
    refused_build(builder, download, os.path.join(tmp, "out-leftover"), "leftover", "a leftover, and no git to ask")

    odd = copy(tree, "odd")
    os.symlink("/etc/hosts", os.path.join(odd, "fixtures", "module", "hosts"))
    refused_build(builder, odd, os.path.join(tmp, "out-odd"), "points outside the folder", "a link out of fixtures/")

    hollow = copy(tree, "hollow")
    shutil.rmtree(os.path.join(hollow, "fixtures"))
    os.mkdir(os.path.join(hollow, "fixtures"))
    refused_build(builder, hollow, os.path.join(tmp, "out-hollow"), "holds no controls", "an empty fixtures/")

    # Sources with both: a source distribution carries the archive, a copy of the repository the folder, and with no
    # git to ask nothing says which of the two holds the controls.
    both = copy(unpacked, "both")
    shutil.copytree(os.path.join(tree, "fixtures", "module"), os.path.join(both, "fixtures", "module"), symlinks=True)
    refused_build(builder, both, os.path.join(tmp, "out-both"), "both a fixtures/ folder and a harnesslib/controls.zip",
                  "an unpacked source distribution with a fixtures/ folder beside its archive")
    damaged = copy(unpacked, "damaged")
    with open(os.path.join(damaged, "harnesslib", archive_name), "r+b") as fh:
        fh.truncate(100_000)
    refused_build(builder, damaged, os.path.join(tmp, "out-damaged"), "is refused", "a source distribution whose archive was cut short")

    stale = copy(unpacked, "stale")
    os.makedirs(os.path.join(stale, "build", "lib", "harnesslib"))
    os.replace(os.path.join(stale, "harnesslib", archive_name), os.path.join(stale, "build", "lib", "harnesslib", archive_name))
    refused_build(builder, stale, os.path.join(tmp, "out-stale"), "no fixtures/ folder", "an archive only an earlier build left")


def stopped_halfway(argv: list, cwd: str, temp: str, copies: int, **env: str) -> None:
    """SIGTERM once the controls are unpacked so many times over: the exit code of a stopped run, and nothing left behind."""
    p = subprocess.Popen(argv, cwd=cwd, env=clean_env(**env), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    until = time.monotonic() + 60
    unpacked = os.path.join(temp, "**", "harness-selftest-controls-*", "fixtures")
    while time.monotonic() < until and p.poll() is None and len(glob.glob(unpacked, recursive=True)) < copies:
        time.sleep(0.05)
    time.sleep(1 if copies == 1 else 0.1)
    reached = p.poll() is None
    p.send_signal(signal.SIGTERM)
    code = p.wait(60)
    step(reached and code == 143 and not os.listdir(temp),
         f"stopped with the controls unpacked {copies} time(s): exit {code}, {len(os.listdir(temp))} temporary folder(s) left")


def controls_run(argv: list, cwd: str, **env: str) -> tuple:
    """(exit code, each control's verdict word by name, the result line, the error stream) of a selftest run."""
    p = run(argv, cwd, **env)
    lines = p.stdout.decode("utf-8", "replace").splitlines()
    verdicts = {line.split()[1].rstrip(":"): line.split()[0] for line in lines if line.startswith(("ok ", "BAD "))}
    last = ([line for line in lines + p.stderr.decode("utf-8", "replace").splitlines() if "selftest:" in line] or ["no result line"])[-1]
    return p.returncode, verdicts, last, p.stderr.decode("utf-8", "replace").strip()


def main() -> int:
    try:
        tracked = controls.git_tracks(REPO, "fixtures")  # asked as the build asks
    except controls.Refused as exc:
        print(f"ERROR installed-copy: a build from here would stop: {exc}")
        return 3
    if tracked is not None:
        try:
            apart = controls.not_as_listed(os.path.join(REPO, "fixtures"), tracked)
        except controls.Refused as exc:
            print(f"ERROR installed-copy: fixtures/ cannot be packed, so a build from here would stop: {exc}")
            return 3
        for names, what in zip(apart, ("a file git does not track in", "a file git tracks missing from")):
            if names:
                print(f"ERROR installed-copy: there is {what} fixtures/, so a build from here would stop: {names[0][:160]}")
                return 3
    with tempfile.TemporaryDirectory() as tmp:
        source = os.path.join(tmp, "source")
        shutil.copytree(REPO, source, symlinks=True, ignore=left_out)
        builder = venv(os.path.join(tmp, "build-env"))
        must([builder, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "setuptools>=70.1"], tmp)
        out = {name: os.path.join(tmp, name) for name in ("direct", "sdist", "rebuilt")}
        for folder in out.values():
            os.mkdir(folder)
        direct = os.path.join(out["direct"], must([builder, "-c", HOOK, "build_wheel", out["direct"]], source).split()[-1])
        sdist = os.path.join(out["sdist"], must([builder, "-c", HOOK, "build_sdist", out["sdist"]], source).split()[-1])
        with tarfile.open(sdist) as tar:
            names = tar.getnames()
            top = names[0].split("/")[0]
            in_sdist = tar.extractfile(f"{top}/harnesslib/{controls.ARCHIVE_NAME}")
            sdist_archive = in_sdist.read() if in_sdist else b""
            tar.extractall(os.path.join(tmp, "unpacked"), filter="data")
        step(not any(n.split("/")[1:2] == ["fixtures"] for n in names) and f"{top}/setup.py" in names,
             f"the source distribution has the archive and setup.py, and no fixtures/ ({len(names)} names)")
        rebuilt = os.path.join(out["rebuilt"], must([builder, "-c", HOOK, "build_wheel", out["rebuilt"]],
                                                     os.path.join(tmp, "unpacked", top)).split()[-1])

        bad_builds(tmp, builder, source, os.path.join(tmp, "unpacked", top), controls.ARCHIVE_NAME)

        packed_now = os.path.join(tmp, "now.zip")
        controls.build(os.path.join(REPO, "fixtures"), packed_now)
        with open(packed_now, "rb") as fh:
            now = fh.read()
        wheels = {}
        for label, path in (("direct", direct), ("rebuilt", rebuilt)):
            with zipfile.ZipFile(path) as zf:
                wheels[label] = {n: zf.read(n) for n in zf.namelist()}
        inside = f"harnesslib/{controls.ARCHIVE_NAME}"
        step(wheels["direct"].get(inside) == now and wheels["rebuilt"].get(inside) == now and sdist_archive == now,
             f"both wheels and the source distribution carry the archive fixtures/ packs today "
             f"({len(now)} bytes, sha256 {hashlib.sha256(now).hexdigest()[:16]})")
        step(wheels["direct"] == wheels["rebuilt"], f"the two wheels are the same, file for file ({len(wheels['direct'])} files)")
        package = {f"harnesslib/{n}": data for n, data in tree_of(os.path.join(source, "harnesslib")).items()}
        package[inside] = now
        shipped = {n: data for n, data in wheels["rebuilt"].items() if ".dist-info/" not in n}
        odd = sorted(set(package) ^ set(shipped)) + sorted(n for n in set(package) & set(shipped) if package[n] != shipped[n])
        step(not odd, f"the wheel holds exactly harnesslib/ as the tree has it, plus the archive ({len(shipped)} files)"
                      + (f"; not so: {odd[:4]}" if odd else ""))

        python = venv(os.path.join(tmp, "install-env"))
        must([python, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-index", "--no-deps", rebuilt], tmp)
        installed = must([python, "-c", "import harnesslib, os; print(os.path.dirname(os.path.abspath(harnesslib.__file__)))"], tmp).strip()
        step(not installed.startswith(REPO + os.sep) and not os.path.exists(os.path.join(os.path.dirname(installed), "fixtures")),
             "the installed copy is outside the checkout and has no fixtures/ beside it")
        before = tree_of(installed)
        project = os.path.join(tmp, "project")
        temp = os.path.join(project, "tmp")
        os.makedirs(temp)
        git_new(project)
        project_before = tree_of(project)
        command, inside_it = [os.path.join(os.path.dirname(python), "harness"), "selftest"], {"TMPDIR": temp, "GIT_DIR": os.path.join(project, ".git")}
        code, there, said, errors = controls_run(command, project, **inside_it)
        step(code == 0 and said.startswith("PASS selftest:") and said.endswith("controls from the package's archive") and not errors,
             f"installed, inside another repository: exit {code}: {said[:160]}" + (f"; error stream: {errors[:160]}" if errors else ""))
        step(tree_of(installed) == before and tree_of(project) == project_before and not os.listdir(temp),
             f"the run left the installed files and the repository as they were, and {len(os.listdir(temp))} temporary folder(s)")
        stopped_halfway(command, project, temp, 1, **inside_it)
        stopped_halfway(command + ["module"], project, temp, 2, **inside_it)
        told = said
        code, here, said, _ = controls_run([sys.executable, os.path.join(REPO, "bin", "harness"), "selftest"], REPO)
        step(code == 0 and said.startswith("PASS selftest:") and said.endswith("controls from the checkout"),
             f"in the checkout: exit {code}: {said[:160]}")
        apart = sorted(n for n in set(here) | set(there) if here.get(n) != there.get(n))
        step(bool(here) and not apart, f"the same {len(here)} control(s) with the same verdicts in both"
                                       + (f"; not so: {apart[:6]}" if apart else ""))
        counts = [re.sub(r", slowest hook process \d+ ms|; controls from .*", "", line) for line in (told, said)]
        step(counts[0] == counts[1], f"the two result lines say the same but for the time and the place: {counts[0][:140]}")
    version = "%d.%d.%d" % sys.version_info[:3]
    if problems:
        print(f"FAIL installed-copy: {len(problems)} check(s) wrong on Python {version}: {problems[0][:160]}")
        return 1
    print(f"PASS installed-copy: an installed copy runs the checkout's {len(here)} controls with the same verdicts, on Python {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
