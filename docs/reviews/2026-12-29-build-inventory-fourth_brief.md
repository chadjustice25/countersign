# Review brief: the build's last check, after a reading that was cut off (fourth reading)

You are an outside reviewer. A model of your vendor has read this change twice today (`src/docs/reviews/2026-12-29-build-inventory_gpt-6.3-astra.md` and `...-second_gpt-6.3-astra.md`). A third reading, of commit `4f431e2`, reached a usage limit and wrote no report. A model from another vendor read that run's trials and their output and changed the code in commit `6e098c3`; `src/docs/reviews/2026-12-29-build-inventory-third_verification.md` says what it took the trials to show and what it did. Nobody outside has read `6e098c3`, and nobody has checked that file's account of the trials. Your report will be published in this repository, word for word.

**Write the report early and keep it current.** The last reading left none. As soon as you have one finding, write the report so far to `report.md` in this folder, and write it again after each further finding. Your final message is the finished report.

**Work within a budget.** Read `change.diff` and the third verification file first. Run the whole selftest and the mutation proof at most once each. Spend your effort on parts 1, 2 and 3.

## What is in this folder

- `src/`: a clone of the repository on the branch `fix/build-inventory`.
- `change.diff`: the change under review (`6e098c3`), against `4f431e2`, which the cut-off reading read.
- `build-env/`: a Python environment with setuptools, for building without the network. In a copy of the sources: `../build-env/bin/python -c 'import sys; from setuptools import build_meta as b; print(b.build_wheel(sys.argv[1]))' OUT` (or `build_sdist`), or `../build-env/bin/python setup.py <commands>`.
- `build-checks.py`: runs the part of `proofs/installed-copy.py` that needs no network, the builds that must stop (`bad_builds`), on a copy of a tree: `python3 build-checks.py src`.

## Rules

- Change no file under `src/`. Experiment in copies beside it (`cp -R src trial-1`; the copy is a clone too).
- There is no network. Do not commit to `src/`, push or install anything outside this folder.
- `python3 src/bin/harness selftest module` runs the group that holds the controls, in seconds.

## The sentence the build has to keep true

**A wheel or source distribution built from a clone carries exactly the control files git tracks under `fixtures/`, with the contents the folder has, or there is no package and the build says why.** It is enforced on the finished file: `check_package` and `differs` in `setup.py` open it again, ask git again and pack `fixtures/` again. The file is removed unless its archive is that pack byte for byte and it holds nothing else but files git tracks and its own metadata, and it is removed too when the question cannot be answered. A second sentence was added: **the build removes no folder and no file it did not make**, except the package it has just made and found wrong. `docs/KNOWN_LIMITS.md` lists what is said not to be covered.

## What to do

1. **The eight rows.** For each row of the table in the third verification file: is the fault it describes real, and is it closed, partly closed, or not closed? Reproduce each against `4f431e2` (`git -C src worktree` is not allowed; `git clone src old && git -C old checkout -q 4f431e2`) and against `src`. Say if the file misdescribes a trial.
2. **Get a wrong package out of a clone.** Any road setuptools or pip offers. Is there a command or option that makes a wheel or source distribution without ending in `check_package`, or that leaves a wrong file behind when the check fails (a second file in the output folder, a file the check does not look at, a check that raises before it removes)? Is a package ever built from a clone with something other than `fixtures/` as git tracks it?
3. **Can the new code do harm?** It now removes two things: half-written archives named `.controls-*` in the folder it packs into (`pack`), and the package that failed or could not be checked (`check_package`). Can either remove something the person did not expect to lose, through an option, a link or an odd working folder? Setuptools itself removes its staging folder after a build; `not_ours` is meant to stop the build before that when the folder holds anything. Can a folder with somebody's files in it still be emptied? Does a build that should work now stop where it is not said to (a plain clone, a linked worktree, an unpacked source distribution, `python -m build`'s wheel made from its own source distribution, an editable install, setuptools 68 without `setuptools.command.bdist_wheel`)?
4. **The comparison of names** is exact now, and the message says when a name differs only in composition. Is that message right in each case? Does anything still compare in another form?
5. **The proof's git commands** (`QUIET_GIT`, `clean_env`, `git_new`, `git_in` in `proofs/installed-copy.py`). Repeat the hook trial and the template trial. Is any git command of the proof left that can run a hook, or write to another repository?
6. **Each new function, broken.** For `differs`, `check_package`, `in_wheel`, `in_sdist`, `Checked.run_command`, `not_ours`, `BdistWheel.run`, `SDist.run` and `SDist.make_distribution` in `setup.py`, and `git_tracks` and `apart` in `harnesslib/controls.py`: a breakage that the 665 controls, the 66 mutations and `build-checks.py` (46 checks) all let through. Show each by making it in a copy. The verification file names one breakage it says nothing catches; say whether a check could.
7. **The documents.** Each sentence `change.diff` adds to or changes in `README.md`, `docs/COMMANDS.md` and `docs/KNOWN_LIMITS.md`: true, false, or cannot be checked from here.

## The report

- Numbered findings, most serious first: a severity (P0 to P3), reproduced or reasoned, the file and line, what is wrong, how you know.
- Then the table for part 1, and a short list of what you checked and found correct.
- If a part has no finding, say so in one line. Do not pad the report.
- End with one line: merge as it is, or fix which findings first.

Write the report as your final message.
