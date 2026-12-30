# Review brief: the build checks the package it has made (third reading)

You are an outside reviewer. A model of your vendor has read this change twice today (`src/docs/reviews/2026-12-29-build-inventory_gpt-6.3-astra.md` and `...-second_gpt-6.3-astra.md`). A model from another vendor answered the second reading in commit `4f431e2` (`src/docs/reviews/2026-12-29-build-inventory-second_verification.md`). Nobody outside has read that answer. Your report will be published in this repository, word for word.

**Work within a budget.** Read `change.diff` first. Run the whole selftest and the mutation proof at most once each. Spend your effort on parts 2 and 3.

## What is in this folder

- `src/`: a clone of the repository on the branch `fix/build-inventory`.
- `change.diff`: the answer under review (`4f431e2`), against the commit the second review read.
- `build-env/`: a Python environment with setuptools, for building without the network. In a copy of the sources: `../build-env/bin/python -c 'import sys; from setuptools import build_meta as b; print(b.build_wheel(sys.argv[1]))' OUT` (or `build_sdist`), or `../build-env/bin/python setup.py <commands>`.
- `build-checks.py`: runs the part of `proofs/installed-copy.py` that needs no network, the builds that must stop (`bad_builds`), on a copy of a tree: `python3 build-checks.py src`.

## Rules

- Change no file under `src/`. Experiment in copies beside it (`cp -R src trial-1`; the copy is a clone too).
- There is no network. Do not commit to `src/`, push or install anything outside this folder.
- `python3 src/bin/harness selftest module` runs the group that holds the controls, in seconds.

## The sentence the build has to keep true

**A wheel or source distribution built from a clone carries exactly the control files git tracks under `fixtures/`, with the contents the folder has, or there is no package and the build says why.** It is now enforced on the finished file: `check_package` in `setup.py` opens it again, asks git again, packs `fixtures/` again, and removes the file unless its archive is that pack byte for byte and its `harnesslib/` holds only files git tracks. `docs/KNOWN_LIMITS.md` lists what this is said not to cover.

## What to do

1. **The nine answers.** For each finding of the second review: closed, partly closed, or not closed. Repeat your reproductions of findings 1, 2, 3, 4 and 6.
2. **Get a wrong package out of a clone.** Any road setuptools or pip offers. Is there a command or option that makes a wheel or source distribution without ending in `check_package`, or that leaves a wrong file behind when the check fails (a second file in the output folder, a file the check does not look at, a check that raises before it removes)? Is a package ever built from a clone with something other than `fixtures/` as git tracks it?
3. **Can the new code do harm?** It removes folders and files: an earlier build's staging folder (`BdistWheel.run`, `SDist.make_release_tree`), half-written archives (`pack`), and the package that failed (`check_package`). Can any of these remove something the person did not expect to lose, through an option, a link or an odd working folder? Does a build that should work now stop (a plain clone, a linked worktree, an unpacked source distribution, `python -m build`'s wheel made from its own source distribution, an editable install, setuptools 68 without `setuptools.command.bdist_wheel`)?
4. **The comparison of names** is exact now, and the message says when a name differs only in composition. Is that message right in each case? Does anything still compare in another form?
5. **The proof's git commands** (`QUIET_GIT`, `clean_env`, `git_new`, `git_in` in `proofs/installed-copy.py`). Repeat your hook trial of finding 7. Is any git command of the proof left that can run a hook, or work on another repository?
6. **Each new function, broken.** For `check_package`, `fresh`, `pack`, `BdistWheel.run`, `SDist.make_distribution` and the `UNCHECKED` guard in `setup.py`, and `git_tracks` and `apart` in `harnesslib/controls.py`: a breakage that the 664 controls, the 65 mutations and `build-checks.py` all let through. Show each by making it in a copy.
7. **The documents.** Each sentence `change.diff` adds to or changes in `README.md`, `docs/COMMANDS.md` and `docs/KNOWN_LIMITS.md`, and each row of the second verification file: true, false, or cannot be checked from here.

## The report

- Numbered findings, most serious first: a severity (P0 to P3), reproduced or reasoned, the file and line, what is wrong, how you know.
- Then the table for part 1, and a short list of what you checked and found correct.
- If a part has no finding, say so in one line. Do not pad the report.
- End with one line: merge as it is, or fix which findings first.

Write the report as your final message.
