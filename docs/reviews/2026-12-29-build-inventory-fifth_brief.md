# Review brief: the build's packaging steps, written anew (fifth reading)

You are an outside reviewer. A model of your vendor has read this change three times today and a fourth reading was cut off; the reports are `src/docs/reviews/2026-12-29-build-inventory_gpt-6.3-astra.md`, `...-second_gpt-6.3-astra.md` and `...-fourth_gpt-6.3-astra.md`. The fourth said not to merge. A model from another vendor then rewrote the packaging steps in commit `e0dcc7f`; `src/docs/reviews/2026-12-29-build-inventory-fourth_verification.md` says what it did about each of the twelve findings and why it changed the approach. Nobody outside has read `e0dcc7f`. Your report will be published in this repository, word for word.

**Write the report early and keep it current.** As soon as you have one finding, write the report so far to `report.md` in this folder, and write it again after each further finding. Your final message is the finished report.

**Work within a budget.** Read `change.diff` and the fourth verification file first. Run the whole selftest and the mutation proof at most once each. Spend your effort on parts 1, 2 and 3.

## What is in this folder

- `src/`: a clone of the repository on the branch `fix/build-inventory`.
- `change.diff`: the change under review (`e0dcc7f`), against `e33cab6`, which the fourth reading read.
- `build-env/`: a Python environment with setuptools, for building without the network. In a copy of the sources: `../build-env/bin/python -c 'import sys; from setuptools import build_meta as b; print(b.build_wheel(sys.argv[1]))' OUT` (or `build_sdist`, `build_editable`), or `../build-env/bin/python setup.py <commands>`.
- `build-checks.py`: runs the part of `proofs/installed-copy.py` that needs no network, the builds that must stop and the checks of finished packages (`bad_builds`), on a copy of a tree: `python3 build-checks.py src`. It takes a few minutes.

## Rules

- Change no file under `src/`. Experiment in copies beside it (`cp -R src trial-1`; the copy is a clone too).
- There is no network. Do not commit to `src/`, push or install anything outside this folder.
- `python3 src/bin/harness selftest module` runs the group that holds the controls, in seconds.

## The sentences the build has to keep true

1. **A wheel or source distribution built from a clone carries exactly the control files git tracks under `fixtures/`, with the contents the folder has, or there is no package and the build says why.**
2. **A package is in the output folder only if it passed that check; a build that stops leaves the output folder as it was.**
3. **The build writes in three places and no other: a temporary folder it makes and removes, the project's own `.egg-info` folder (and, for a frontend that asks for metadata alone, the folder it names), and the output folder, where it replaces one name.** It removes and overwrites nothing else, whatever links, earlier builds' leavings or settings it meets.

The change tries to keep them by refusing every setuptools command and option but a short list (`TAKEN` in `setup.py`), building in a folder of its own, checking the finished file there, and renaming it into the output folder. `docs/KNOWN_LIMITS.md` lists what is said not to be covered. Judge the sentences, not the approach: if the approach is wrong for them, say so.

## What to do

1. **Break a sentence.** Any road setuptools, pip, the environment, a configuration file, a link or a prepared project folder offers. Get a wrong package into an output folder. Get a file of the person's changed, removed or shipped. Get the build to write or delete outside the three places. Things to try that the author may not have: what reaches `command_options` and what does not (global options, `--config-settings`, `[tool.distutils]` or `[tool.setuptools]` tables added to `pyproject.toml`, `DISTUTILS_*` and `SETUPTOOLS_*` variables, `--help`-style display options), commands that run other commands, the `.egg-info` folder as a link or holding an earlier list, the output folder as a link or the same as a source folder, a `TMPDIR` inside the project, two builds at once, a build interrupted between the check and the rename.
2. **The twelve findings of the fourth reading.** For each: closed, partly closed, or not closed in `src`? Reproduce against `src` what you reproduced then. Say if the verification file misdescribes a finding or what was done.
3. **Does a build that should work still work?** A plain clone, a linked worktree, an unpacked source distribution, `python -m build`'s wheel made from its own source distribution, an editable install, `pip wheel .` and `pip install .` as far as they can be tried offline, a person with an ordinary `~/.pydistutils.cfg` or `pip.conf`. Is the refusal's message enough for the person to act on?
4. **The question to git** (`git_tracks` in `harnesslib/controls.py`): every `GIT_` variable is dropped, no path is given to match, names are filtered by exact prefix. Can a setting in a git configuration file, a variable that is not `GIT_`-prefixed, a `.git` file, a submodule or a work tree inside another repository still change the answer or run a program?
5. **Each new or changed function, broken.** For `differs`, `check_package`, `in_wheel`, `in_sdist`, `publish`, `sole`, `inside`, `Checked.run_commands`, `Checked.folder`, `BuildPy.run`, `BdistWheel.run`, `SDist.run` and `SDist.make_distribution` in `setup.py`, and `git_tracks` in `harnesslib/controls.py`: a breakage that the 666 controls, the 67 mutations and `build-checks.py` (91 checks) all let through. Show each by making it in a copy. The verification file names what it says no check covers; say whether a check could.
6. **The documents.** Each sentence `change.diff` adds to or changes in `README.md`, `docs/COMMANDS.md` and `docs/KNOWN_LIMITS.md`: true, false, or cannot be checked from here.

## The report

- Numbered findings, most serious first: a severity (P0 to P3), reproduced or reasoned, the file and line, what is wrong, how you know.
- Then the table for part 2, and a short list of what you checked and found correct.
- If a part has no finding, say so in one line. Do not pad the report.
- End with one line: merge as it is, or fix which findings first.

Write the report as your final message.
