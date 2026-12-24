# The second review of the content gate's older gaps: what held, and what was changed (2026-12-23)

The review is `2026-12-23-content-gate-gaps-second_gpt-6.3-astra.md`, word for word. It read commit `045b8e2`, the fixes for the first review, and **blocked** it: four P1, one P2, one P3. The reviewed files were the same before and after, by checksum.

The reviewer's scripts for the four P1, the P2 and the display half of the P3 were run again on a second copy (macOS, Python 3.13; the traceback on 3.11). **All of them reproduced.** The JSON half of the P3 was not rerun as the reviewer wrote it; a mutation of the same kind is now in the proof.

Three of the P1 had one cause. The first fix read the staged configuration with a second, looser reader, and whatever that reader let through became an exclusion nobody had checked. **That reader is gone.** An exclusion counts when the project's `content.json` is a regular file, staged just as it is on disk. Nothing in the staged copy is interpreted.

| Finding | What was changed | Control |
|---|---|---|
| P1: a harness policy elsewhere in the same checkout excludes without being staged | In a git checkout the patterns must be the project's own. The harness's layer can no longer supply them. | `error-exclude-in-the-harness-layer` |
| P1: `git commit` with paths, or `-a`, hands the hook another index than the one checked | An index in this checkout's own git folder is followed, for the configuration and for every file. One elsewhere is still ignored. | `error-exclude-not-in-the-index-of-the-commit`, `negative-term-in-the-index-of-the-commit` |
| P1: a staged link, a key written twice, or a list of terms is accepted | The staged file must be a regular file and the same bytes as the one on disk, which the ordinary reader has judged. | `error-exclude-staged-as-a-link`, `error-exclude-staged-with-a-key-twice`, `error-exclude-staged-with-terms` |
| P1: deeply nested JSON ends in a traceback that prints the installation path | The staged file is not parsed. The ordinary reader had the same fault for the file on disk; it now answers ERROR. | `error-project-layer-nested-too-deeply` |
| P2: a term is printed when a path holds it with an accented letter in the other case | Covering works on text and ignores the case of every letter. | `negative-other-case-of-an-accented-letter-in-a-shown-path` |
| P3: two places that read alike cannot be told apart | They are numbered, `(place 1 of 2)`, in both forms of output. | `negative-two-paths-shown-alike`, extended |

After the change the reviewer's scripts give an ERROR, or a covered result, for each finding. Selftest: 549 of 549 controls on Python 3.13 and 3.11. Mutation proof: 29 mutations; in the full run 28 were right and one had an expected list that lacked a new control. The list was corrected and that mutation run again: right.

## One change for people who use it

A change to the `notes` of a project's `content.json` that is not staged is now an ERROR when the file also excludes something. The reviewed version let it pass. Staging the file clears it.

## Not done

- A letter written as two characters (an accent apart from its letter) is not covered in print. The opening text says so.
- An outside reviewer read this version the same evening and blocked it again. That review covers the contract branch too, so its record is with it: `2026-12-23-both-branches_verification.md`, on `docs/contract-and-guide`.
