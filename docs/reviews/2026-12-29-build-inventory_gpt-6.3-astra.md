> The reviewer's final message, word for word. GPT-6.3 Astra at high effort, through `codex exec`, on 2026-12-29, 01:00 to 01:09 PST, 92,932 tokens, exit 0. It read a clone of the branch `fix/build-inventory` at commit `23fd5d8`, in a folder outside the repository, with the brief `2026-12-29-build-inventory_brief.md`. Its line numbers are that commit's. What was done about each finding is in `2026-12-29-build-inventory_verification.md`.

# Outside review of the build’s check of `fixtures/`

Reviewed `fix/build-inventory` at `23fd5d8` against `da1b478` on macOS, with Python 3.13.7, setuptools 84.2.1 and Git 2.54.0.

**Recommendation: fix findings 1 and 2 before merging.** Both reproductions from December 28 now stop with useful messages. I found another way to build an incomplete wheel whose installed selftest passes, and a way for the new installation proof to commit files in the repository from which it was run.

## Findings

### 1. P1 — The installation proof can commit the caller’s files and change its checkout

**Reproduced.** `proofs/installed-copy.py:68–73,125–141,208–214`.

`clean_env()` leaves `GIT_DIR` and `GIT_WORK_TREE` in the environment. Git obeys those variables even when the proof starts it in a temporary copy.

I set both to absolute paths pointing at a disposable checkout of this branch. Its Git status was clean. I put a file named `ignored.txt` under `build/`, confirmed Git ignored it, and ran `bad_builds()` with the supplied builder.

The proof’s `git add -A -f` staged that file in the calling checkout. Its new commit, named `the tree`, committed the file there under `proof@example.invalid`. Its sparse-checkout command then removed `fixtures/lint/` from that checkout. Several checks reported failures afterwards. The commit and sparse checkout remained.

The forced add predates this change. The commit and sparse checkout are new. Clear inherited Git repository and index settings before running the proof’s Git commands, including its initial inventory check. Verify that the temporary repository is the one Git will operate on before changing it.

### 2. P1 — A clone missing all of `fixtures/` can ship an old archive

**Reproduced.** `setup.py:65–71,84–103`, `.gitignore:6`, `README.md:42,69`.

`tracked()` is called only when `fixtures/` is a directory. Otherwise the build accepts a readable `harnesslib/controls.zip`, even in a clone.

I packed an archive without the lint group, left it at that ignored path, and used Git’s sparse checkout to omit all of `fixtures/`. Git status was clean. Git still listed 2,436 tracked paths there and reported none deleted.

The wheel built successfully both with Git available and with an empty `PATH`. Its archive held 1,759 entries. I installed it and ran the commands.

- `harness selftest` exited 0 with **567 controls**.
- `harness selftest lint` reported that the group did not exist.

All 92 lint cases were missing. The archive agreed with its own manifest.

Check for a clone before choosing the archive fallback. A clone whose index lists controls must refuse an absent `fixtures/`, even when a valid archive is available.

### 3. P2 — The build checks one inventory and packs another

**Reproduced.** `setup.py:67–83,97–103`, `harnesslib/controls.py:165–182`.

`not_as_listed()` scans the folder. `controls.build()` scans it again. The entries from the second scan are never compared with Git’s list.

During an ordinary wheel build I used Git’s trace output to time the creation of `fixtures/late.txt`, 30 milliseconds after `git ls-files` exited. The build succeeded. The wheel’s manifest contained the file as its 2,437th entry. Git still reported it as untracked.

This needs a concurrent change. Compare the paths of the entries actually being packed with the inventory, and write the archive from those same entries and blobs.

### 4. P2 — A clean checkout can be refused because Git and the disk compose a letter differently

**Reproduced.** `setup.py:53,71–79`, `harnesslib/controls.py:176–177`.

On this Mac, with `core.precomposeunicode=true`, I created `fixtures/é.txt` using `e` followed by a combining acute accent, added it and committed it in a disposable copy.

Git status was clean. Neither `git ls-files --others` nor `--deleted` reported anything. Git listed the name with the single character `é`. Python read the two-character spelling from the directory.

The build told me the file was untracked and suggested adding it. A fresh linked worktree of the same commit built successfully because its disk spelling agreed with Git’s.

The archive already accounts for equivalent Unicode spellings when checking collisions. The inventory comparison needs to account for Git’s filename conversion while preserving the distinction between genuinely different names.

### 5. P3 — The proof’s initial check can disagree with the build or end in a traceback

**Reproduced.** `proofs/installed-copy.py:68–82,208–214`, `setup.py:43,69–73`.

With `GIT_INDEX_FILE` pointing at a nonexistent alternate index, the clean clone built with all 2,436 entries. The proof exited 3 claiming a file was untracked and a build would stop. The build deliberately removes that variable.

With an untracked link pointing outside `fixtures/`, the build gave one useful error line. The proof exited 1 with an uncaught `controls.Refused` traceback from its new initial comparison.

Use the same Git environment and refusal handling for both checks.

### 6. P3 — The controls miss a replacement that preserves the file count and incomplete reporting of extras

**Reproduced by mutation.** `fixtures/module/positive-controls-round-trip/probe.py:203–221`, `proofs/controls-archive-mutations.py:164–170`.

All four negative controls are genuine. Each changes the disk independently of the expected list, and each requires the correct difference in the correct direction.

I tried two further breakages separately. All 76 module controls passed each time.

- Return two empty lists whenever the actual and expected counts agree. This accepts a rename or a missing file replaced by a stray one.
- Return only the first extra path. This loses every subsequent extra.

No case requires both differences at once, or multiple extras in sorted order. A case with two removals and two additions, including a change of letter case, would cover both gaps. The present implementation handles these differences correctly.

## Documentation check

| Changed statement | Verdict | Evidence |
|---|---|---|
| `README.md:21,31,38` — 659 cases, the same cases installed, and twelve without a required reason | **True** | Both complete runs passed with identical verdicts. I counted 647 cases with `reason_contains` and twelve without it. |
| `README.md:42` — every tracked file is checked, extras and omissions stop the build, including sparse omissions | **False** as an unconditional guarantee | Findings 2 and 3. The original partial sparse checkout is caught. |
| `README.md:42` — edits are packed as they are | **True** for entries the archive permits | I verified changed file contents and a file replaced with an internal link. The comparison concerns paths. |
| `README.md:42` — a clone stops when Git cannot be started | **False** as an unconditional guarantee | Finding 2. With `fixtures/` present it stops. |
| `README.md:42` — sources without `.git` have only the usual leftover checks for inventory | **True** | `setup.py:28,41–42,56–58,80–82`. An ordinary stray file was packed. Archive validity checks still apply. |
| `README.md:48` — `main` has gained the fix | **Cannot be checked from here** | The supplied repository has only `fix/build-inventory`. It has no `main` ref or `v0.1.1` tag. |
| `README.md:48,65` — five new cases and two new mutations, bringing the totals to 659 and 57 | **True** | The parent has 654 cases and 55 mutations. The complete mutation proof passed. |
| `README.md:67` — the December 28 response was documents only | **True** for the original response | The changes from `6756b73` through `3a6e603` are confined to the README and `docs/`, including the archived review probe. |
| `README.md:67` — no outside reviewer read those changes or the December 29 fix | **Cannot be checked from here** as a historical claim | The verification records report the earlier review status. Publication of this report makes the statement about the December 29 fix obsolete. |
| `README.md:69` — no code fault was fixed in the original response, and the faults were listed | **True** | The history and December 28 verification agree. |
| `README.md:69` — the first finding has since been fixed, with the stated guarantees | **False** in full | Both original examples are fixed. Findings 2 and 3 remain. |
| `README.md:69` — the other three faults are still listed | **True** | December 28 findings 3, 6 and 7 remain under Lint in `docs/KNOWN_LIMITS.md`. |
| `docs/KNOWN_LIMITS.md` — removal of the two former entries at lines 28–29 | **True** for the two original reproductions | Both now stop. The narrower exception in finding 2 remains undocumented. |
| `docs/COMMANDS.md:70` — 57 archive breakages, each caught by the expected controls | **True** | The complete proof reported 57 mutations and zero wrong results. CI invokes both proofs, although `.github/workflows/ci.yml:63` still calls this step “55 breakages”. |

## What passed

- **December 28 reproductions — no finding.** A stray file with Git absent from `PATH` stopped the build with instructions to put Git on `PATH` or use a source copy without `.git`. A sparse checkout without lint stopped with the count of 677 missing files, examples and instructions to include the whole folder. Neither produced a wheel.
- **Ordinary inventory comparisons — no further finding.** A case-only file rename, a file replaced by a directory, missing files marked `skip-worktree` or `assume-unchanged`, an untracked directory containing a file, and a staged removal whose file remained on disk were refused. A staged removal also removed from disk was accepted, consistent with using the index. Empty directories contributed no entries.
- **Ordinary builds — no finding.** A plain clone, a linked worktree, a clone inside another repository, sources without `.git`, an unpacked source distribution and an editable installation worked. The editable installation passed all 76 module controls.
- **The two new build checks in a clean environment — no finding.** The sparse checkout is genuine. I confirmed 677 lint paths marked `skip-worktree`, none reported deleted, and no lint directory. The no-Git check uses a clean inventory, which establishes that Git’s absence alone stops the build. The independent stray-file trial confirms the original failure is covered.
- **The complete proofs — passed.** I substituted the supplied build environment for the network-dependent setuptools installation in a copy of the installation proof. The direct wheel, source distribution and rebuilt wheel carried identical archives. The installed copy and checkout passed the same 659 controls. All 57 archive mutations produced exactly their expected failures.

The supplied `src/` remained clean at `23fd5d8`.
