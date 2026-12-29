# The second review of the build's check of `fixtures/`: what held, and what was changed (2026-12-29)

The review is `2026-12-29-build-inventory-second_gpt-6.3-astra.md`, word for word: GPT-6.3 Astra at high effort, through `codex exec`, of the answer (`e6ad27a`) to its own first review. The brief is `2026-12-29-build-inventory-second_brief.md`. Its recommendation was to **fix findings 1 to 6 before merging**.

Every finding was checked against the files before anything was changed. **All nine hold.**

## Why the fault kept coming back

This was the fourth time a reviewer got a wrong package out of a clone. Each fix had put a check on the way to the package: on the folder, then on the archive as it was packed. Setuptools copies that archive twice more before a wheel exists, and has options that skip the packing altogether. The first review's answer said the entries "that go into the archive are the ones compared". That was true of the archive and said nothing of the wheel.

## The sentence the build has to keep true

**A wheel or source distribution built from a clone carries exactly the control files git tracks under `fixtures/`, with the contents the folder has, or there is no package and the build says why.** It is now enforced on the finished file, once, where every road ends:

- After setuptools has made the wheel or source distribution, the build opens it again (`check_package` in `setup.py`).
- Git is asked again what it tracks, and `fixtures/` is packed again into a temporary folder.
- The package's archive must equal that pack byte for byte, and its `harnesslib/` may hold only files git tracks there, plus the archive.
- If not, the package is removed and the build stops with one line.

The checks on the way stay, so that an ordinary mistake is told early and plainly.

## What was done about each finding

| # | Finding | What was done |
|---|---|---|
| 1 | P1. Setuptools stages the wheel in a second folder and leaves a newer-dated archive there alone | The final check. An earlier build's staging folder is also removed before the wheel is staged, so the ordinary build after a kept one succeeds with the fresh archive |
| 2 | P1. `--skip-build`, and `build_py --build-lib other bdist_wheel`, ship what an earlier build left | The final check: both now stop and remove the wheel. Commands that make or install a package by a road without that check (`install`, `bdist_egg` and four more) are refused |
| 3 | P1. A build killed while packing leaves its half-written file where the next build collects it | Such files are removed before packing, and an earlier build's staging folder for a source distribution is removed too. The final check refuses any file in the package's `harnesslib/` that git does not track |
| 4 | P1. Compared in composed form, two tracked names become one, and a tracked file can go missing unseen | **The first review's answer to its finding 4 is withdrawn.** Names are compared as they are spelt. A disk that changes a name's composition now stops the build, and the message says that this is the cause; it is listed in `docs/KNOWN_LIMITS.md`. A refusal that is wrong is safe, and a missing control that passes is not |
| 5 | P2. The list from git is taken before the last look at the folder | The final check asks git again after the package is made. What remains is a change in the instant after that, listed in `docs/KNOWN_LIMITS.md` |
| 6 | P2. A clone in which git tracks no controls takes the archive lying in `harnesslib/` | A clone's controls come from `fixtures/` and nowhere else, whether git tracks many or none |
| 7 | P2. The proof's git commands run inherited hooks, and git's upkeep removes files while a repository is copied | Every git command of the proof runs with hooks, upkeep and collection off, and inherited `GIT_CONFIG*` settings are dropped. `git init`, `status` and `ls-files` go through the same guarded call as the rest |
| 8 | P3. The proof and the build ask git in different environments; no git gives the proof a traceback | Both ask through one function, `controls.git_tracks`. Its refusal is one ERROR line in the proof |
| 9 | P3. Seven breakages pass all three test sets | Six are closed by a control, a mutation or a build check (table below). The seventh, leaving the list out of the call that packs, is no longer a way to a wrong package: the final check catches what it lets through |

The seven breakages of finding 9:

| Breakage | Now caught by |
|---|---|
| Listed names not normalized | Gone with the normalizing; the reverse breakage (compare in composed form) turns `negative-controls-listed-other-composition` red |
| The list read twice | Control `positive-controls-listed-one-use`, and a mutation |
| `extra` and `gone` exchanged in the refusal | The two packing controls now print both lists; a mutation |
| The packing refuses only for extras | Control `negative-controls-listed-when-packing-missing`; a mutation |
| `.git` must be a folder | Build check: a linked worktree with a file git does not track |
| Leftovers looked for outside clones only | Build check: a leftover git tracks |
| The list left out of the packing call | Not caught by a test of its own. The final check stops the wrong package; build checks for `--skip-build` and for a second build folder show that it does |

## Checks after the changes

The numbers are in the commit message of the change, and in the pull request.

**No outside reviewer has read these changes.**
