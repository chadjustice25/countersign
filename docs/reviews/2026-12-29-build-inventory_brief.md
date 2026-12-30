# Review brief: the build's check of `fixtures/` (finding 1 of the review of 2026-12-28)

You are an outside reviewer. The change here was written with a model from another vendor. It answers the first finding of the review of this repository that a model of your vendor made on 2026-12-28 (`src/docs/reviews/2026-12-28-before-public_gpt-6.3-astra.md`, finding 1). Your report will be published in this repository, word for word.

## What is in this folder

- `src/`: a clone of the repository on the branch `fix/build-inventory`.
- `change.diff`: the change under review, against the commit before it (version 0.1.1).
- `build-env/`: a Python environment that has setuptools, so that you can build without the network. To build a wheel from a copy of the sources into an empty folder `OUT`, run this inside the copy:

  ```
  ../build-env/bin/python -c 'import sys; from setuptools import build_meta as b; print(b.build_wheel(sys.argv[1]))' OUT
  ```

## Rules

- Change no file under `src/`. To experiment, copy what you need into a new folder beside it (`cp -R src trial-1`; the copy is a clone too).
- There is no network. `src/proofs/installed-copy.py` needs it once and cannot run here; `build-env/` stands in for that step. Do not commit to `src/`, push or install anything outside this folder.
- Python 3.11 or later is present. `python3 src/bin/harness selftest module` runs the group that holds the new controls, in seconds; `python3 src/bin/harness selftest` runs everything in about two minutes.

## What the change claims

1. A build from a clone holds `fixtures/` against every file git tracks there (`setup.py`, `harnesslib/controls.py`: `not_as_listed`). It stops when the folder holds a file git does not track, and when it lacks one git tracks, as a sparse checkout that leaves controls out does.
2. A build from a clone stops when git cannot be started, instead of packing what is there.
3. Five new controls in `fixtures/module/` (`*-controls-listed-*`) and two new mutations in `proofs/controls-archive-mutations.py` cover the comparison. Two new checks in `proofs/installed-copy.py` cover the two builds that must stop.
4. `README.md`, `docs/KNOWN_LIMITS.md` and `docs/COMMANDS.md` say what the code now does. Two entries were taken out of `docs/KNOWN_LIMITS.md`.

## What to do

1. Repeat your two reproductions of 2026-12-28 (a stray file with no `git` on the `PATH`; a sparse checkout without one control group). Does the build stop in both, with a line a person can act on?
2. Try to get a wheel out of a clone whose `fixtures/` is not what git tracks. Think of what git and a disk can do: a file renamed only in letter case, a file turned into a folder or a link, entries marked skip-worktree or assume-unchanged by hand, a file staged for removal, an untracked folder, git's environment variables, a `.git` that is a file (a linked worktree), a clone inside another repository.
3. Try to make a build stop that should work: a plain clone, a linked worktree, a copy of the sources without `.git`, an unpacked source distribution, an editable install.
4. Read `not_as_listed`, its five controls (they share `fixtures/module/positive-controls-round-trip/probe.py`) and the two mutations. Is each negative control a real one? What does the function do that no control would notice if it broke?
5. Read the two new checks in `proofs/installed-copy.py` (`bad_builds`). Do they show what they say? Is the sparse checkout there a faithful one?
6. Check each sentence the diff adds to or changes in `README.md`, `docs/KNOWN_LIMITS.md` and `docs/COMMANDS.md` against the code. For each say: true, false, or cannot be checked from here.

## The report

- Numbered findings, most serious first.
- For each: a severity (P0 to P3), whether you reproduced it or reasoned it, the file and line, what is wrong, and how you know.
- Then a short list of what you checked and found correct.
- If a part has no finding, say so in one line. Do not pad the report.

Write the report as your final message.
