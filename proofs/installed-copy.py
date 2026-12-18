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
  runs `harness selftest` from an empty folder with the same controls and the same verdicts as
  `bin/harness selftest` here, says its controls came from the package's archive, and leaves
  the installed files and the empty folder as they were.

Needs the network once, to fetch setuptools into the build environment; the install itself is
offline. Run from the repository's root: python3 proofs/installed-copy.py
"""
import fnmatch
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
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


def run(argv: list, cwd: str, **more: object) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
    return subprocess.run(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **more)


def must(argv: list, cwd: str) -> str:
    p = run(argv, cwd)
    if p.returncode != 0:
        print(f"ERROR installed-copy: {' '.join(argv[-3:])[:120]} gave exit {p.returncode}: "
              f"{(p.stderr.decode('utf-8', 'replace').strip().splitlines() or ['no output'])[-1][:200]}")
        sys.exit(3)
    return p.stdout.decode("utf-8", "replace")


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


def controls_run(argv: list, cwd: str) -> tuple:
    """(exit code, each control's verdict word by name, the result line) of a selftest run."""
    p = run(argv, cwd)
    lines = p.stdout.decode("utf-8", "replace").splitlines()
    verdicts = {line.split()[1].rstrip(":"): line.split()[0] for line in lines if line.startswith(("ok ", "BAD "))}
    last = ([line for line in lines + p.stderr.decode("utf-8", "replace").splitlines() if "selftest:" in line] or ["no result line"])[-1]
    return p.returncode, verdicts, last


def main() -> int:
    sys.path.insert(0, REPO)
    from harnesslib import controls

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
        empty = os.path.join(tmp, "empty")
        os.mkdir(empty)
        code, there, said = controls_run([os.path.join(os.path.dirname(python), "harness"), "selftest"], empty)
        step(code == 0 and said.startswith("PASS selftest:") and said.endswith("controls from the package's archive"),
             f"installed, from an empty folder: exit {code}: {said[:160]}")
        step(tree_of(installed) == before and not os.listdir(empty), "the run left the installed files and the empty folder as they were")
        code, here, said = controls_run([sys.executable, os.path.join(REPO, "bin", "harness"), "selftest"], REPO)
        step(code == 0 and said.startswith("PASS selftest:") and said.endswith("controls from the checkout"),
             f"in the checkout: exit {code}: {said[:160]}")
        apart = sorted(n for n in set(here) | set(there) if here.get(n) != there.get(n))
        step(bool(here) and not apart, f"the same {len(here)} control(s) with the same verdicts in both"
                                       + (f"; not so: {apart[:6]}" if apart else ""))
    version = "%d.%d.%d" % sys.version_info[:3]
    if problems:
        print(f"FAIL installed-copy: {len(problems)} check(s) wrong on Python {version}: {problems[0][:160]}")
        return 1
    print(f"PASS installed-copy: an installed copy runs the checkout's {len(here)} controls with the same verdicts, on Python {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
