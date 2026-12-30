# How the package is built, and what the build checks

This page was moved here from the README on 2026-12-30. Its sentences are unchanged; only the headings are new. The reviews of this part, round by round, are the `build-inventory` files in [reviews](reviews).

## What an installed copy carries

An installed copy carries its controls as one archive, packed from `fixtures/` when the package is built. `harness selftest` there unpacks them into a private temporary folder, checking every byte, runs them, removes the folder, and says in its result line where its controls came from.

## What the build checks

A build from a clone checks the wheel or source distribution it has made, and not only the packing on the way. It builds in a temporary folder of its own, opens the finished file again and asks git again what it tracks. The file is put in the output folder only if its archive is, byte for byte, what a pack of `fixtures/` gives at that moment, it has every module of the package, and it holds nothing else that would be installed or built from but files git tracks and the metadata files setuptools writes. Otherwise the build stops and the output folder is as it was.

## When the build stops

So the build stops if `fixtures/` holds a file git does not track or lacks one it does (a sparse checkout that leaves controls out, or the whole folder, is such a case), and when git cannot be started in a clone or will not say. Edits are packed as they are. Names are compared as they are spelt.

## What the build accepts

The build takes an output folder and nothing else, which is what `pip` and `python -m build` give it, and makes one package a run. Every other setuptools command and option is refused (`setup.py install`, `bdist_egg`, `--skip-build`, `--bdist-dir` and the like), from the command line, an alias, a `setup.cfg` or a configuration file of the person's: each of them sends setuptools to stage in, build from, install into or clear some other folder. A source distribution is made as `.tar.gz` only.

## What the build trusts

The build trusts its own two files, `setup.py` and `pyproject.toml`: an edit to either is an edit to the build. It trusts nothing else. In the project it writes only in `countersign.egg-info/`, as setuptools does, and stops unless that is a plain folder of the files setuptools writes there.

## What is not covered

What the check does not cover is listed in [KNOWN_LIMITS.md](KNOWN_LIMITS.md). In sources without `.git`, only a few usual leftovers (`.DS_Store`, `__pycache__` and the like) are noticed. Two ways of installing are not supported, because the tool refuses its own settings files when they are links: uv's `--link-mode symlink` and setuptools' `editable_mode=strict` (the build refuses the second).
