# Review brief: the answer to the review of the build's check of `fixtures/` (second reading)

You are an outside reviewer. A model of your vendor read the first version of this change earlier today and made six findings (`src/docs/reviews/2026-12-29-build-inventory_gpt-6.3-astra.md`). A model from another vendor then changed the code in answer to each (`src/docs/reviews/2026-12-29-build-inventory_verification.md`). Nobody outside has read that answer. Your report will be published in this repository, word for word.

This fault has come back three times: each fix closed the case a reviewer showed and left another road to the same fault. So do not stop at checking that the six cases are closed.

## What is in this folder

- `src/`: a clone of the repository on the branch `fix/build-inventory`.
- `change.diff`: the answer under review, against the commit the first review read (`23fd5d8`).
- `whole.diff`: the first version and the answer together, against version 0.1.1.
- `build-env/`: a Python environment that has setuptools, so that you can build without the network. To build a wheel from a copy of the sources into an empty folder `OUT`, run this inside the copy:

  ```
  ../build-env/bin/python -c 'import sys; from setuptools import build_meta as b; print(b.build_wheel(sys.argv[1]))' OUT
  ```

- `build-checks.py`: runs only the part of `proofs/installed-copy.py` that needs no network, the builds that must stop (`bad_builds`), on a copy of a tree. `python3 build-checks.py src` prints one line a check and the number of problems. A second argument names a `setup.py` to put in place of the tree's own.

## Rules

- Change no file under `src/`. To experiment, copy what you need into a new folder beside it (`cp -R src trial-1`; the copy is a clone too).
- There is no network. The whole of `src/proofs/installed-copy.py` needs it once and cannot run here. Do not commit to `src/`, push or install anything outside this folder.
- Python 3.11 or later is present. `python3 src/bin/harness selftest module` runs the group that holds the controls, in seconds; `python3 src/bin/harness selftest` runs everything in about two minutes; `python3 src/proofs/controls-archive-mutations.py` runs the 61 breakages in a few minutes.

## The sentence the build has to keep true

**A wheel or source distribution built from a clone holds exactly the control files git tracks under `fixtures/`, with the contents the folder has, or the build stops and says why.** A copy of the sources with no `.git` (an unpacked source distribution, a downloaded archive) is packed as it is found; that is stated in the README and is not a fault.

## What to do

1. **The six answers.** For each finding of the first review, say whether the answer closes it: closed, partly closed, or not closed. Repeat your own reproductions where you made them.
2. **Another road.** Walk every way `harnesslib/controls.zip` can come to be in a wheel or source distribution that `setup.py` builds: the fresh pack, the archive already in the tree, the copy setuptools makes into `build/`, the `sdist` and `build_py` commands and any other command setuptools would run, an editable install, a second build in the same tree, a build that is interrupted. For each say whether the sentence above holds, and how you know. Try to get a wheel out of a clone that breaks the sentence.
3. **Each new function, broken.** For `apart`, `not_as_listed`, `NotAsListed` and the `listed` argument of `build` in `harnesslib/controls.py`, and for `tracked`, `check_sources` and `pack` in `setup.py`: find a way to break the function that the 662 controls, the 61 mutations and `build-checks.py` would all let through. Show each one by making the breakage in a copy and running them.
4. **The comparison of names.** Names are compared in their composed form (NFC). Can that hide a difference the build ought to stop for? Can two tracked files differ only so, and what happens then?
5. **The proof's own git commands.** Read `clean_env` and `git_in` in `proofs/installed-copy.py`. Start `build-checks.py` with git's environment variables set against a disposable clone you make in this folder (`GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY`, `GIT_CEILING_DIRECTORIES`, `GIT_CONFIG_GLOBAL`, `GIT_CONFIG_COUNT` with keys). Is that clone changed in any way? Is any git command of the proof left unguarded? Does `setup.py`'s own call of git obey a variable it should not?
6. **The documents.** Check each sentence `change.diff` adds to or changes in `README.md` and `docs/COMMANDS.md`, and each row of `docs/reviews/2026-12-29-build-inventory_verification.md`, against the code. For each say: true, false, or cannot be checked from here.

## The report

- Numbered findings, most serious first.
- For each: a severity (P0 to P3), whether you reproduced it or reasoned it, the file and line, what is wrong, and how you know.
- Then the table for part 1, and a short list of what you checked and found correct.
- If a part has no finding, say so in one line. Do not pad the report.
- End with one line: merge as it is, or fix which findings first.

Write the report as your final message.
