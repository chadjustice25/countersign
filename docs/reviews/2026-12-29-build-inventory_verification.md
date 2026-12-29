# The review of the build's check of `fixtures/`: what held, and what was changed (2026-12-29)

The review is `2026-12-29-build-inventory_gpt-6.3-astra.md`, word for word: GPT-6.3 Astra at high effort, through `codex exec`, of the branch `fix/build-inventory` at commit `23fd5d8`. The brief it was given is `2026-12-29-build-inventory_brief.md`, unchanged. The change it read is the fix of the first finding of the review of 2026-12-28. Its recommendation was to **fix findings 1 and 2 before merging**.

- **Run:** 2026-12-29, 01:00 to 01:09 PST, 92,932 tokens, exit 0.
- **What it was given:** a clone of the branch in a folder outside the repository, the change as a diff against version 0.1.1, and a Python environment with setuptools, since it had no network.
- **What it left:** the clone was unchanged afterwards (`git status` clean, HEAD still `23fd5d8`).

Every finding was checked against the files before anything was changed. **All six hold, and all six were answered in code.**

> **Later the same day:** a second review read this answer and found it wanting in five of the six rows; row 4 was withdrawn. See `2026-12-29-build-inventory-second_verification.md`. The table below is left as it was written.

## What was done about each finding

| # | Finding | How it was checked | What was done |
|---|---|---|---|
| 1 | The install proof's own git commands obey `GIT_DIR` and `GIT_WORK_TREE`, so run under a hook it could stage, commit and thin the caller's checkout | Read in `proofs/installed-copy.py`: `clean_env()` kept git's variables. The commit and the sparse checkout were new in the change under review | The proof drops git's variables that name a repository, and each of its commands that changes a repository first asks git which one it is in and stops if it is not the proof's own copy. Tried: with both variables pointing at a disposable clone, all fifteen build checks pass and that clone is as it was (same HEAD, nothing staged, not sparse, no commit by the proof) |
| 2 | A clone with no `fixtures/` at all, beside an archive an earlier build left, ships that archive | Reproduced with a new check in the proof: a sparse checkout that leaves all of `fixtures/` out, a whole archive at `harnesslib/controls.zip`, git calling the checkout clean. With `setup.py` as reviewed, a wheel is built | The build asks git before it looks for the folder. A clone in which git tracks controls and `fixtures/` is not there stops. The new check is in `proofs/installed-copy.py` and fails against the reviewed `setup.py` |
| 3 | The build compares one listing of the folder and packs another | Read in `setup.py` and `harnesslib/controls.py`: two scans | `controls.build` takes the list and holds the entries it is about to pack against it; nothing is written if they differ. One control (`negative-controls-listed-when-packing`) and one mutation |
| 4 | A clean checkout is refused when git lists a letter as one character and the disk gives it as a letter and a mark | Reproduced by a control: a file made with the two-character spelling, listed with the one-character spelling, was reported as both extra and missing | Names are compared in their composed form. Two names that differ only so cannot both be packed, so nothing is hidden by it. One control (`positive-controls-listed-other-composition`) and one mutation |
| 5 | The proof's first check can disagree with the build (`GIT_INDEX_FILE`) or end in a traceback (a link out of `fixtures/`) | Read in `proofs/installed-copy.py` | The same dropping of git's variables as in 1; a folder that cannot be listed is now one ERROR line and exit 3 |
| 6 | No control needs both differences at once, or more than one extra path | Both of the reviewer's breakages were written as mutations and ran green against the five controls of the reviewed commit | One control (`negative-controls-listed-both-ways`: two paths come and two go, one by a change of letter case only) and two mutations, which are the reviewer's two |

Also changed from the reviewer's table of the documents: the README's sentence about the build now names the missing folder and says that the packed entries are the ones compared; the CI step that named a count of breakages no longer does.

## Checks after the changes

The numbers are in the commit message of the change that answers the review, and in the pull request.

**No outside reviewer has read these changes.**
