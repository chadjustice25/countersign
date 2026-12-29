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
  earlier build left), when git will not say or cannot be started in a clone, when a leftover lies
  in there and the sources are no clone, when
  fixtures/ cannot be packed, and when the archive that came with the sources is damaged or missing, though
  an earlier build left one;
- a build from a clone checks the wheel or source distribution it has made: it stops, and leaves no
  package, when that carries an earlier build's archive (setuptools told to skip the build step, or to
  build into another folder; one byte changed is enough), a second archive that pip would install over
  the first, a module git does not track, or part of fixtures/ in a source distribution; when git cannot
  be started for that last check; for a source distribution in another form than .tar.gz; and for a
  command whose package it cannot check, under an alias too;
- a build removes no folder it did not make: over a folder it would put a package together in that
  holds a file already, its own from an earlier build or somebody's, it stops and the file stays;
- a linked worktree and a clone git tracks no controls in are clones; a leftover git tracks is a
  leftover; after a killed build's half-written archives the next wheel carries the fresh one and none
  of them; and an index or a repository named in the environment does not change what the build asks
  git about.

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
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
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


def finished_packages(tmp: str, builder: str, whole: str, archive_name: str, no_git: str) -> None:
    """What the build checks last is the package itself: the roads on which the packing on the way is not what ships,
    and the folders of somebody's that a build must not empty."""
    def copy(name: str) -> str:
        made = shutil.copytree(whole, os.path.join(tmp, name), symlinks=True)
        git_in(made, "update-index", "-q", "--refresh")
        return made

    def old_archive(folder: str) -> str:
        os.makedirs(folder, exist_ok=True)  # a build that stopped has left the modules there already
        controls.build(os.path.join(whole, "fixtures", "module"), os.path.join(folder, archive_name))  # whole, and not this tree's
        return os.path.join(folder, archive_name)

    def out(name: str) -> str:
        return os.path.join(tmp, "out-" + name)

    def put(path: str, data: bytes) -> str:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
        return path

    with open(os.path.join(whole, "pyproject.toml"), encoding="utf-8") as fh:
        project = fh.read()
    full_name = "-".join(re.search(rf'^{key} = "([^"]+)"', project, re.M).group(1) for key in ("name", "version"))
    os.makedirs(os.path.join(tmp, "fresh-archive"))
    controls.build(os.path.join(whole, "fixtures"), os.path.join(tmp, "fresh-archive", archive_name))
    with open(os.path.join(tmp, "fresh-archive", archive_name), "rb") as fh:
        fresh = fh.read()
    not_fresh = "is not what a pack of the controls gives now"

    # Told to skip the build step, setuptools makes the wheel from what an earlier build left in build/lib.
    for name, more, label in (("skipped", [], "a wheel made with --skip-build from an earlier build's archive"),
                              ("skipped-kept", ["--keep-temp"], "the same, told to keep its staging folder")):
        tree = copy(name)
        old_archive(os.path.join(tree, "build", "lib", "harnesslib"))
        refused_setup(builder, tree, out(name), ["bdist_wheel", "--skip-build", *more, "--dist-dir", out(name)], not_fresh, label)
    # The same where git cannot be started for the last check: a wheel nobody could check does not stay either.
    unasked = copy("unasked")
    old_archive(os.path.join(unasked, "build", "lib", "harnesslib"))
    refused_setup(builder, unasked, out("unasked"), ["bdist_wheel", "--skip-build", "--dist-dir", out("unasked")],
                  "git cannot be started", "a wheel made with --skip-build, and no git to ask at the last check", PATH=no_git)
    # An archive of the right length with one byte changed: the comparison is of the bytes.
    close = bytearray(fresh)
    close[len(close) // 2] ^= 1
    nearly = copy("nearly")
    put(os.path.join(nearly, "build", "lib", "harnesslib", archive_name), bytes(close))
    refused_setup(builder, nearly, out("nearly"), ["bdist_wheel", "--skip-build", "--dist-dir", out("nearly")],
                  not_fresh, "a wheel whose archive has the right length and one byte changed")
    # Told to build into another folder, it packs there and makes the wheel from build/lib all the same.
    elsewhere = copy("elsewhere")
    old_archive(os.path.join(elsewhere, "build", "lib", "harnesslib"))
    refused_setup(builder, elsewhere, out("elsewhere"),
                  ["build_py", "--build-lib", os.path.join(tmp, "other-lib"), "bdist_wheel", "--dist-dir", out("elsewhere")],
                  not_fresh, "a wheel made from build/lib after the packing went to another folder")
    # A second archive where pip unpacks a wheel's data over the package: the checked one would be overwritten on install.
    shadow = copy("shadow")
    old_archive(os.path.join(shadow, "build", "lib", full_name + ".data", "purelib", "harnesslib"))
    refused_setup(builder, shadow, out("shadow"), ["bdist_wheel", "--dist-dir", out("shadow")],
                  "neither in harnesslib/ nor its metadata", "a wheel with a second archive that pip would install over the first")
    # A file in the package's folder that git does not track would ship beside the modules.
    stray = copy("stray")
    put(os.path.join(stray, "harnesslib", "stray.py"), b"x = 1\n")
    refused_build(builder, stray, out("stray-wheel"), "are not in git: 'harnesslib/stray.py'", "a wheel with a module git does not track")
    refused_setup(builder, stray, out("stray-sdist"), ["sdist", "--dist-dir", out("stray-sdist")],
                  "are not in git: 'harnesslib/stray.py'", "a source distribution with a module git does not track")
    # A source distribution told to carry part of fixtures/: a wheel built from it would pack that part, with no git to ask.
    named = copy("named")
    put(os.path.join(named, "MANIFEST.in"), b"recursive-include fixtures/module *.json\n")
    git_in(named, "add", "MANIFEST.in")
    refused_setup(builder, named, out("named"), ["sdist", "--dist-dir", out("named")],
                  "from fixtures/, which it must not carry", "a source distribution told to carry part of fixtures/")
    # A source distribution in a form the last check does not read.
    forms = copy("forms")
    for asked in ("zip", "gztar,zip"):
        refused_setup(builder, forms, out("forms-" + asked.replace(",", "-")),
                      ["sdist", "--formats=" + asked, "--dist-dir", out("forms-" + asked.replace(",", "-"))],
                      "is made as .tar.gz only", f"a source distribution asked for as {asked}")
    # Commands that make or install a package by a road that is not checked, and one of them under another name.
    unchecked = copy("unchecked")
    for command in ("bdist", "bdist_dumb", "bdist_egg", "bdist_rpm", "install", "install_lib"):
        refused_setup(builder, unchecked, out("unchecked-" + command), [command],
                      f"`{command}` makes or installs a package this build cannot check", f"the command {command}")
    put(os.path.join(unchecked, "setup.cfg"), b"[aliases]\nlegacy = bdist_egg\n")
    old_archive(os.path.join(unchecked, "build", "lib", "harnesslib"))
    refused_setup(builder, unchecked, out("alias"), ["legacy", "--skip-build", "--dist-dir", out("alias")],
                  "`bdist_egg` makes or installs a package this build cannot check", "bdist_egg under another name, from an alias")
    # Folders a build is told to stage in, or finds from an earlier build. Setuptools copies into them without clearing
    # them and removes them afterwards, so the build stops before it: a person's file there neither ships nor is lost.
    theirs = copy("theirs")
    note = put(os.path.join(theirs, "notes", "valuable"), b"not the build's")
    refused_setup(builder, theirs, out("theirs"), ["bdist_wheel", "--bdist-dir", "notes", "--dist-dir", out("theirs")],
                  "is there already and is not empty", "a wheel told to stage in a folder that holds somebody's file")
    kept_note = put(os.path.join(theirs, full_name, "valuable"), b"not the build's")
    refused_setup(builder, theirs, out("theirs-sdist"), ["sdist", "--dist-dir", out("theirs-sdist")],
                  "is there already and is not empty", "a source distribution whose staging folder holds somebody's file")
    step(os.path.isfile(note) and os.path.isfile(kept_note), "and both files are still there")
    kept = copy("kept")
    os.makedirs(out("kept-first"))
    must([builder, "setup.py", "-q", "bdist_wheel", "--keep-temp", "--dist-dir", out("kept-first")], kept)
    staged = glob.glob(os.path.join(kept, "build", "bdist.*", "wheel", "harnesslib", archive_name))
    step(len(staged) == 1, f"a build told to keep its staging folder leaves {len(staged)} staged archive(s)")
    refused_build(builder, kept, out("kept"), "is there already and is not empty", "the next build, over that staging folder")
    # What a build that was killed while it packed leaves in build/lib: the next build ships none of it.
    killed = copy("killed")
    for name in (".controls-one", ".controls-two"):
        put(os.path.join(killed, "build", "lib", "harnesslib", name), b"what a killed build was writing")
    os.makedirs(out("killed"))
    built = run([builder, "-c", HOOK, "build_wheel", out("killed")], killed).returncode == 0
    wheels = glob.glob(os.path.join(out("killed"), "*.whl"))
    if built and len(wheels) == 1:
        with zipfile.ZipFile(wheels[0]) as zf:
            built = zf.read("harnesslib/" + archive_name) == fresh and not any(".controls-" in n for n in zf.namelist())
    step(built and len(wheels) == 1,
         "after a killed build's two half-written archives: the next wheel carries the fresh archive and neither of them")
    # The caller's environment says where git should look. The build asks about its own folder all the same.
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
    finished_packages(tmp, builder, whole, archive_name, no_git)
    with open(os.path.join(clone, ".gitignore"), "a", encoding="utf-8") as fh:
        fh.write("\n.DS_Store\n")
    with open(os.path.join(clone, "fixtures", "module", ".DS_Store"), "wb") as fh:
        fh.write(b"x")
    refused_build(builder, clone, os.path.join(tmp, "out-untracked"), "not in git", "a file git ignores among the controls")
    # git's own test setting for a clone that belongs to somebody else, as one mounted into a container does. The
    # machine's settings are left out: a CI runner's may trust every folder, and git would then not refuse.
    refused_build(builder, clone, os.path.join(tmp, "out-owner"), "git cannot say", "a clone git will not read",
                  GIT_TEST_ASSUME_DIFFERENT_OWNER="1", GIT_CONFIG_SYSTEM=os.devnull, GIT_CONFIG_GLOBAL=os.devnull)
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
        must([builder, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "setuptools>=68"], tmp)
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
