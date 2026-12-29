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
  an earlier build left one.

It does not start on a checkout whose own build would stop for what git says of fixtures/. Its own
git commands run only in the copies it makes: git's variables that name a repository are dropped
from the environment, and each command that changes a repository first asks git which one it is in.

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


# Under a hook these name the caller's repository, and git obeys them wherever it is started.
GIT_SAYS_WHERE = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
                  "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE", "GIT_PREFIX")


def clean_env(**more: str) -> dict:
    """The caller's environment without what would send Python or git elsewhere; `more` is set after that."""
    dropped = ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV") + GIT_SAYS_WHERE
    return dict({k: v for k, v in os.environ.items() if k not in dropped}, **more)


def run(argv: list, cwd: str, **env: str) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=cwd, env=clean_env(**env), stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def must(argv: list, cwd: str) -> str:
    p = run(argv, cwd)
    if p.returncode != 0:
        print(f"ERROR installed-copy: {' '.join(argv[-3:])[:120]} gave exit {p.returncode}: "
              f"{(p.stderr.decode('utf-8', 'replace').strip().splitlines() or ['no output'])[-1][:200]}")
        sys.exit(3)
    return p.stdout.decode("utf-8", "replace")


def git_in(folder: str, *argv: str) -> str:
    """Run git in a repository this proof made, and only there: these commands stage, commit and thin a checkout."""
    top = run(["git", "rev-parse", "--show-toplevel"], folder)
    if top.returncode != 0 or os.path.realpath(top.stdout.decode("utf-8", "replace").strip()) != os.path.realpath(folder):
        print(f"ERROR installed-copy: git would not work on the proof's own copy in {os.path.basename(folder)}/ but on "
              "another repository; nothing was changed there")
        sys.exit(3)
    return must(["git", *argv], folder)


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
    must(["git", "init", "-q"], clone)
    git_in(clone, "add", "-A", "-f")
    # A clone as git made it, built where there is no git to start: nothing says what belongs in fixtures/.
    no_git = os.path.join(tmp, "path-without-git")
    os.mkdir(no_git)
    refused_build(builder, clone, os.path.join(tmp, "out-no-git"), "git cannot be started", "a clone, and no git on the PATH", PATH=no_git)
    # A sparse checkout that leaves one group out. Its files were never written, and git does not call them deleted.
    sparse = shutil.copytree(clone, os.path.join(tmp, "sparse"), symlinks=True)
    git_in(sparse, "-c", "user.name=proof", "-c", "user.email=proof@example.invalid", "-c", "commit.gpgsign=false",
           "-c", "core.hooksPath=" + os.devnull, "commit", "-q", "-m", "the tree")
    git_in(sparse, "sparse-checkout", "set", "--no-cone", "/*", "!/fixtures/lint/")
    deleted = must(["git", "ls-files", "--deleted", "--", "fixtures"], sparse).split()
    step(not os.path.exists(os.path.join(sparse, "fixtures", "lint")) and not deleted,
         f"a sparse checkout leaves fixtures/lint/ out, and git calls {len(deleted)} file(s) deleted")
    refused_build(builder, sparse, os.path.join(tmp, "out-sparse"), "are missing from fixtures/", "a sparse checkout without one group")
    # The same with all of fixtures/ left out, and a whole archive lying where an earlier build leaves one. Git calls
    # the checkout clean; the archive is not this checkout's, and must not be taken for its controls.
    bare = shutil.copytree(sparse, os.path.join(tmp, "bare"), symlinks=True)
    git_in(bare, "update-index", "-q", "--refresh")  # a copy's files have new dates, and git leaves in place what it has not looked at
    git_in(bare, "sparse-checkout", "set", "--no-cone", "/*", "!/fixtures/")
    shutil.copyfile(os.path.join(unpacked, "harnesslib", archive_name), os.path.join(bare, "harnesslib", archive_name))
    dirty = must(["git", "status", "--porcelain"], bare).split()
    step(not os.path.lexists(os.path.join(bare, "fixtures")) and not dirty,
         f"a sparse checkout leaves all of fixtures/ out, an archive lies there, and git calls {len(dirty)} file(s) changed")
    refused_build(builder, bare, os.path.join(tmp, "out-bare"), "fixtures/ is not there", "a sparse checkout without fixtures/, beside an old archive")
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
    sys.path.insert(0, REPO)
    from harnesslib import controls

    if os.path.lexists(os.path.join(REPO, ".git")):
        tracked = [n[len("fixtures/"):] for n in must(["git", "ls-files", "-z", "--", "fixtures"], REPO).split("\0") if n]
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
        must(["git", "init", "-q"], project)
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
