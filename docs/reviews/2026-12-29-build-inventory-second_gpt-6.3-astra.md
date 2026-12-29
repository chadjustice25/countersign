> The reviewer's final message, word for word. GPT-6.3 Astra at high effort, through `codex exec`, on 2026-12-29, 12:05 to 12:36 PST, 146,694 tokens, exit 0. It read a clone of the branch `fix/build-inventory` at `852bba7` (the answer under review is `e6ad27a`), in a folder outside the repository, with the brief `2026-12-29-build-inventory-second_brief.md`, and left the clone clean. Its line numbers are that commit's. Not yet answered.

# Second outside review of the build’s check of `fixtures/`

Reviewed `fix/build-inventory` at `852bba7`, including the answer at `e6ad27a` to the review of `23fd5d8`. Tested on macOS with Python 3.13.7, setuptools 84.2.1 and Git 2.54.0.

**The build can still ship an incomplete wheel whose installed selftest passes.** I also recovered the contents of a removed control from both a wheel and a source distribution built after an interruption.

## Findings

### 1. P1 — Setuptools can ship an older archive after the checked archive has been built

**Reproduced.** `setup.py:119–125,134`, setuptools `command/bdist_wheel.py:453–489`, `_distutils/command/install_lib.py:112–122`, `_distutils/file_util.py:116`.

`BuildPy` writes the checked archive into `build/lib/harnesslib/`. Setuptools copies that directory into a second directory, `build/bdist.*/wheel/`, and makes the wheel from the second one. That copy can leave a newer-dated destination alone.

I built a wheel without the lint group, using `--keep-temp` to retain the staging directory. I restored the tracked lint group and gave the staged archive a modification time an hour ahead. I then ran an ordinary `build_wheel`, without special options.

| Location | Entries | Archive SHA-256 prefix |
|---|---:|---|
| Fresh archive in `build/lib/` | 2,442 | `2fae97e0493a` |
| Archive in the resulting wheel | 1,765 | `86921fbdb556` |

The wheel installed successfully. Its selftest exited 0 with **570 controls**. `harness selftest lint` exited 3 because there was no such group. All 92 lint cases were missing.

A subsequent build, after setuptools had removed the staging directory, carried all 2,442 entries.

The build needs to establish what goes into the finished wheel. Checking the archive written by `BuildPy` alone cannot do that.

### 2. P1 — Other setuptools command paths bypass the check entirely

**Reproduced.** `setup.py:119–134`, setuptools `command/bdist_wheel.py:453–459`, `_distutils/command/install_lib.py:112–122`.

I obtained three further successful builds.

- With the old 1,765-entry archive in `build/lib/`, `build_wheel` with `--build-option=--skip-build` shipped it from a checkout whose tracked controls had been restored. Git was absent from `PATH`.
- With no previous build directory and a sparse checkout missing lint, the same option produced a wheel containing no controls archive at all.
- With the old archive in the default build directory, `setup.py build_py --build-lib other bdist_wheel` wrote the correct 2,442-entry archive into `other/` and shipped the old 1,765-entry archive from `build/lib/`.

The last example needs neither a misleading timestamp nor `--skip-build`. The custom `build_py` command ran successfully.

Refuse unsupported command combinations or enforce the inventory at the point where the wheel takes its files.

### 3. P1 — An interrupted build can put removed control contents into the next release

**Reproduced.** `harnesslib/controls.py:216–228`, `setup.py:119–131`, setuptools `_distutils/command/install_lib.py:120–122` and `_distutils/command/sdist.py:503–522`.

`controls.build` makes its temporary archive inside the directory that will be packaged. Its exception handler cannot run after `SIGKILL`.

I added a tracked file with recognizable contents, stopped `build_py` during the archive write, removed that file from Git and disk, and confirmed that Git status was clean. I built an ordinary wheel.

The wheel contained the correct `controls.zip` **and** an 18,150,518-byte `harnesslib/.controls-*` file holding the removed contents.

I repeated the experiment with `sdist`. The next source distribution contained the correct archive and a 14,589,149-byte unfinished archive holding the removed contents.

The temporary files need to live outside the trees setuptools collects, or those trees need to be made fresh and their contents checked before publication. Checking only the named archive misses this disclosure.

### 4. P1 — NFC comparison can silently lose a tracked file, even in a clean checkout

**Reproduced.** `harnesslib/controls.py:178–187,207–213,267–273`, `docs/reviews/2026-12-29-build-inventory_verification.md:18`.

`apart` constructs two dictionaries keyed by normalized names. Two different tracked names with the same key become one wanted entry.

I used `git update-index --index-info` in a disposable clone to put both of these paths in a commit.

- `fixtures/caf\u00e9.txt`
- `fixtures/cafe\u0301.txt`

Git retained both entries, including when their blobs differed. This disk held one file. Both a wheel and a source distribution built with 2,443 archive entries against 2,444 tracked paths.

I then gave both tracked entries identical contents. Git status was clean with `core.precomposeunicode` both true and false. The wheel still silently omitted a path.

I also tested a single tracked composed spelling with the decomposed spelling reported as untracked by Git. The build accepted the substitution.

`one_spelling` checks the entries found on disk. It cannot see the second tracked name that the dictionary discarded. On a disk holding both entries, it would refuse them.

Reject collisions in the tracked inventory before comparing it. Account separately for a filesystem's conversion of a single filename. The verification's assertion that normalization hides nothing is false.

### 5. P2 — The second comparison still uses an earlier Git inventory

**Reproduced with a timed change.** `setup.py:78–88,105–112`, `harnesslib/controls.py:207–211`.

I used a Python profiling callback at entry to `controls.build`, after `check_sources` had returned, to make three independent changes.

| Change | Result |
|---|---|
| Create an untracked `late.txt` | Refused |
| Remove a tracked file | Refused |
| Remove a file from the index with `git rm --cached`, then give it new contents | Wheel built with the newly untracked contents |

In the third case the bytes in the wheel were written only after Git stopped tracking the file. They never existed in the folder while the file was tracked.

The answer fixes the original two-scan reproduction. The inventory is still a snapshot taken before the final scan. Recheck Git's inventory after gathering the entries, and refuse a changed inventory. A build requiring a stable checkout should say so.

### 6. P2 — A clone with an empty control inventory still takes the archive fallback

**Reproduced.** `setup.py:78–99,106–110`.

I put a valid 2,442-entry archive at `harnesslib/controls.zip` and ran `git rm -r fixtures` in a disposable clone. Git listed zero paths under `fixtures/`.

Both the wheel and source distribution shipped the 2,442-entry archive.

`if listed` treats an empty Git inventory like the absence of Git metadata. `tracked()` already distinguishes those cases with `[]` and `None`. The fallback needs to preserve that distinction.

The new sparse-checkout test catches the original reproduction because its index remains populated.

### 7. P2 — The proof still runs inherited Git hooks, and copying its repository can race Git maintenance

**Reproduced.** `proofs/installed-copy.py:71–102,145–167,300`.

The eight requested Git environment settings, with ordinary configuration keys, left my disposable caller unchanged. All fifteen checks passed. I compared file contents, link targets, modification times and modes, including `.git/`.

Two further trials exposed remaining dependencies.

- With `GIT_CONFIG_COUNT` setting `core.hooksPath` to the disposable caller's hooks directory, its `post-index-change` hook ran four times and wrote its log into that caller. All fifteen checks passed. The recorded working directories were the proof's `clone`, `sparse` and `bare` copies. The top-level check correctly identified those directories, but did not prevent the inherited hook from running.
- Three independent runs of `build-checks.py` failed at line 163 with `shutil.Error`. Loose Git objects and temporary maintenance files disappeared while `copytree` was copying `.git/objects/`. All three retries with `maintenance.auto=false` passed. `harnesslib/selftest.py:1349–1355` already takes precautions against this race.

Only the commit disables hooks explicitly. The two `git init` calls at lines 146 and 300 and the `git status` at line 167 also bypass `git_in`. Status can refresh the index. The two direct `ls-files` calls are read-only inventory queries.

Make the proof's Git configuration predictable across all its commands, disable hooks and automatic maintenance in its temporary repositories, and check the repository identity before commands that can update an existing index.

### 8. P3 — The proof and build still disagree about some Git environments

**Reproduced.** `setup.py:41–53`, `proofs/installed-copy.py:71–91,237–247`.

`setup.py` drops four Git variables. The proof drops eight.

With `GIT_OBJECT_DIRECTORY` naming a nonexistent directory, the proof's initial comparison passed. The ordinary wheel build stopped because Git could not recognize the repository.

With Git absent from `PATH`, the proof's initial comparison ended in an uncaught `FileNotFoundError` and exit 1. The build gave its intended error line.

With inherited `GIT_CONFIG_COUNT` setting `safe.directory=*`, the proof's ownership-refusal test failed even though it had replaced the global and system configuration files. The build refused the stray `.DS_Store` instead of reporting the ownership error.

Use the same repository-location environment for both inventory queries, handle failure to start Git in the proof, and isolate the ownership test from inherited configuration keys.

### 9. P3 — Seven independent breakages survive all three test sets

**Reproduced by mutation.** `fixtures/module/positive-controls-round-trip/probe.py:203–241`, `proofs/controls-archive-mutations.py:164–183,191–199`, `proofs/installed-copy.py:132–206`.

I made each change in a separate copy. **Each passed all 662 controls, all 61 archive mutations with exactly their expected failures, and all fifteen build checks.** I also ran the three sets on a copy containing all seven changes together. The maintenance retries described in finding 7 were necessary for three of the individual build-check runs.

| Function and line | Deliberate breakage | Independent demonstration of the fault |
|---|---|---|
| `apart`, `controls.py:186` | Stop normalizing the listed names | A composed disk name against a decomposed listed name was reported both extra and missing. The existing control tests the other direction. |
| `not_as_listed`, `controls.py:197` | Convert `listed` to a list to test emptiness, then reuse the original iterable | A one-use iterator naming the folder's only file reported that file as extra. |
| `NotAsListed`, `controls.py:62` | Exchange `self.extra` and `self.gone`, leaving the message intact | A lone extra was returned through the missing-files attribute. |
| `build(listed=…)`, `controls.py:210` | Raise only for extras | A folder missing one of two listed files was packed successfully. |
| `tracked`, `setup.py:41` | Require `.git` to be a directory | A linked worktree shipped an untracked file. |
| `check_sources`, `setup.py:85–87` | Check leftovers only outside clones | A force-added `.DS_Store` was packed. The original code refused it. |
| `pack`, `setup.py:112` | Omit `listed` from the call to `controls.build` | The timed addition from finding 5 entered a wheel as its 2,443rd entry. |

The last breakage restores the first review's packing fault at the call site. The new packing control calls `controls.build` directly. The mutation proof copies `bin`, `harnesslib` and `fixtures`, leaving `setup.py` out altogether.

## The six answers

| First finding | Verdict | Second reading |
|---|---|---|
| 1. Proof commits and thins the caller's checkout | **Partly closed** | The original redirection no longer worked. HEAD, index, ignored file and checkout were unchanged. Inherited hooks and unguarded commands remain in finding 7. |
| 2. Missing `fixtures/` beside an old archive | **Partly closed** | The sparse checkout now stops with and without Git. The previous `setup.py` failed the new check. Findings 1, 2 and 6 provide other ways to ship an old archive. |
| 3. Compare one listing, pack another | **Partly closed** | The original late addition entered the wheel with the old code and stopped with the new code. A late removal also stopped. Finding 5 remains. |
| 4. Refuse a clean checkout over composition | **Partly closed** | The original single-name example built successfully. Finding 4 shows the new comparison accepting a missing tracked path. |
| 5. Proof's initial comparison disagrees or gives a traceback | **Partly closed** | The alternate index was ignored. The outside link produced one error line and exit 3. Finding 8 remains. |
| 6. Equal counts and incomplete reporting of extras | **Closed** | Both original breakages passed all 76 module controls at `23fd5d8`. Both turned the new `listed-both-ways` case red, as expected. |

## What passed

- **Ordinary packaging — no further finding.** A plain clone and a linked worktree built correctly. A normal second build carried edited bytes. A previous archive in the source tree did not displace a fresh pack. A normal rebuild after interruption during wheel staging replaced the older archive when its timestamp was older.
- **Sparse and stray files — no further finding.** A genuine sparse checkout missing lint had 677 tracked paths absent and no Git-reported deletions. The wheel, source distribution and editable build all refused it. A stray file and no Git on `PATH` also stopped the build.
- **Editable builds — no further finding.** Both ordinary source forms produced editable wheels without an embedded archive. The clone's editable build checked its sources.
- **Installation proof — passed offline.** In a copy I substituted the supplied builder for the network-dependent setuptools installation. The direct wheel, source distribution and rebuilt wheel carried the same 1,517,583-byte archive. Both wheels agreed file for file. The installed and checkout runs passed the same 662 controls. Both termination checks passed and left no temporary folders.
- **Source preservation — passed.** The supplied `src/` remained clean at `852bba7`.

## Documentation check

### README and commands

| Changed statement | Verdict | Evidence |
|---|---|---|
| `README.md:21` — 662 cases, each with a verdict, all but twelve with required reason text | **True** | 662 expectation files, 650 with `reason_contains`. |
| `README.md:31,38` — 662 checkout cases and the same 662 installed | **True** | The complete offline installation proof passed. |
| `README.md:42` — the installed archive is packed from `fixtures/`, checked, unpacked temporarily, run and removed, with its origin reported | **True** for the ordinary installation | Verified by the installation proof and `selftest.py:1300–1331`. Finding 3 qualifies the claim that only one archive is carried. |
| `README.md:42` — every Git-tracked file is checked and extras or omissions stop the build | **False** | Findings 1–6. |
| `README.md:42` — sparse omissions, including the entire folder, stop the build | **True** for the ordinary checked commands | Both sparse reproductions stopped. Finding 2 defeats the unconditional claim. |
| `README.md:42` — the entries going into the archive are the ones compared | **False** as a package guarantee | True inside a fresh `controls.build` with a list. Findings 1, 2, 4 and 6 defeat the wider statement. |
| `README.md:42` — edits are packed as they are | **False** as an unconditional guarantee | Ordinary edited contents were preserved. The stale staging copy in finding 1 can displace them. |
| `README.md:42` — a clone stops when Git cannot be started | **False** as an unconditional guarantee | Finding 2. Ordinary checked commands stopped correctly. |
| `README.md:42` — sources without `.git` have only the usual leftover checks for inventory | **True** | `setup.py:41–42,56–58,78–99`. Archive validity checks still apply. |
| `README.md:42` — the two named symlink installation modes are unsupported | **Cannot be checked from here** in full | The restriction is documented. I did not run both installation modes. |
| `README.md:48` — version and case-count history | **True** | `v0.1.0` has 652 cases, `v0.1.1` has 654 and 55 archive mutations. This branch adds eight cases and six mutations. |
| `README.md:48` — `main` has gained the fix | **Cannot be checked from here** | The supplied clone has both tags but no `main` ref. |
| `README.md:65` — 61 archive mutations | **True** | Complete mutation runs reported 61 with zero wrong results. |
| `README.md:67` — December 28's original response was documents only | **True** | The changes from `6756b73` through `3a6e603` are confined to README and `docs/`. |
| `README.md:67` — the fix received an outside reading and the answer had not | **Cannot be checked from here** as a complete historical claim | The first report is present. Publication of this second reading makes the last clause obsolete. |
| `README.md:69` — the December 28 review made ten findings, the original response fixed none in code, and the other three faults remain listed | **True** | The review, verification, history and Lint section of `KNOWN_LIMITS.md` agree. |
| `README.md:69` — the first fault has since been fixed with the stated guarantees | **False** | Findings 1–6. |
| `README.md:69` — the second review made six findings, all upheld and answered | **True** if “answered” means changes were made | The six responses are present. Five remain incomplete. |
| `docs/COMMANDS.md:70` — the installation and archive proofs run in CI, and the 61 archive mutations turn the expected controls red | **True** | The workflow invokes both proofs and the complete mutation runs passed. The installation proof covers the refusals it explicitly exercises. |

### Verification of the first review

| Row in `2026-12-29-build-inventory_verification.md` | Verdict | Evidence |
|---|---|---|
| 1, line 15 | **False** in full | The reported fifteen-check result is reproducible. The assertion that every repository-changing command first checks its repository is too broad. Finding 7. |
| 2, line 16 | **True** | A populated Git inventory beside an absent folder stops the ordinary build. The new check fails against the old `setup.py`. |
| 3, line 17 | **True** for `controls.build` with the supplied inventory | The same scan supplies the comparison and packed contents. Findings 4 and 5 qualify what that comparison establishes. |
| 4, line 18 | **False** | Two tracked names can collapse to one wanted name. Finding 4. |
| 5, line 19 | **True** for the two reported reproductions | The alternate index and outside link are handled. The environments are still different in finding 8. |
| 6, line 20 | **True** | Repeated both original mutations against the earlier controls and confirmed the new expected failures. |

The CI step no longer names an obsolete mutation count. The commit message contains the reported check counts. The pull request could not be checked offline.

**Recommendation — fix findings 1–6 before merging, with regression tests covering the finished packages and the build call sites.**