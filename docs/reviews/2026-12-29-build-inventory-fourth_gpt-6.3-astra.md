> The reviewer's final message, word for word. GPT-6.3 Astra at high effort, through `codex exec`, on 2026-12-29, 17:04 to 17:12 PST, 121,330 tokens, exit 0. It read a clone of the branch `fix/build-inventory` at `e33cab6` (the change under review is `6e098c3`), in a folder outside the repository, with `2026-12-29-build-inventory-fourth_brief.md` as its brief. What was done about each finding is in `2026-12-29-build-inventory-fourth_verification.md`.

# Fourth review of the build inventory · 6e098c3

**Do not merge.** A wheel build emptied a nonempty directory and left its contents in the wheel. In a separate trial, pip installed a wheel left by a failed build with 572 of 665 controls. I also built a wheel successfully with a file outside Git’s exact `fixtures/` inventory.

## Findings

1. **P0 · Reproduced · setup.py:229–250, 260–266.** With a file in `notes` and no `notes/new`, `bdist_wheel --bdist-dir notes/new/..` passed `not_ours`. Staging created the missing component. Cleanup then emptied `notes` and failed with ENOENT. The unchecked wheel contained my file. Even a pre-existing empty directory passed directly as the stage disappeared. Use a fresh private stage and restrict recursive cleanup to that directory.

2. **P1 · Reproduced · setup.py:241–250.** A cleanup error skips the last check. I ran `build_py`, replaced its archive with a valid 572-case copy, then ran `bdist_wheel --skip-build --bdist-dir stage/.`. Setuptools wrote the wheel, then failed with EINVAL removing `stage/.`. Pip installed the wheel, its CLI imported, and its manifest had 572 cases. Keep output private until cleanup and validation succeed.

3. **P1 · Reproduced · setup.py:177–189, 243–250, 265–268.** Setuptools writes through existing output links. I linked the expected wheel filename to a personal file, once by symlink and once by hard link. A failed check removed the output name and reported success, but the other file had been overwritten with the stale wheel. A symlinked sdist likewise left a rejected tarball at its target. Publish verified output by atomic replacement.

4. **P1 · Reproduced · setup.py:213–217, 241–245.** The wheel’s install exemption permits writes outside staging. `bdist_wheel --skip-build install_lib --install-dir notes` installed the stale archive under `notes/harnesslib/` before rejecting the wheel. With `[install_egg_info]` and `install_dir = notes` in `setup.cfg`, a successful build deleted my file in `notes/countersign-0.1.1-py3.13.egg-info/`. Check the resolved destinations of the install subcommands before running them.

5. **P1 · Reproduced · setup.py:125–130, 226.** `build_py --build-lib .` deleted my source file `harnesslib/.controls-notes`. An ordinary wheel build did the same through a `build/lib/harnesslib` symlink to the source. The prefix proves no ownership. Remove only temporary files created by this run.

6. **P1 · Reproduced · harnesslib/controls.py:211–223.** I indexed `Fixtures/extra.txt` while the case-insensitive disk held `fixtures/extra.txt`. The ordinary query listed 2,448 paths and the build refused the extra file. With `GIT_ICASE_PATHSPECS=1`, Git returned 2,449, the code stripped the differently spelled prefix, and the wheel shipped `extra.txt`. Filter the full listing by exact directory prefix.

7. **P1 · Reproduced · setup.py:144–154.** Any metadata suffix passes. The build accepted `build/lib/other.dist-info/notes.txt` and pip rejected the resulting wheel for having two metadata directories. A tracked manifest also put untracked `other.egg-info/notes.txt` into a successful sdist. Restrict exceptions to the project’s generated metadata.

8. **P1 · Reproduced · proofs/installed-copy.py:430, harnesslib/controls.py:213–216.** The proof’s first `git ls-files` bypasses `clean_env` and `QUIET_GIT`. An inherited `core.fsmonitor` hook wrote a marker and `GIT_TRACE2_EVENT` wrote a trace in a second disposable repository before preflight stopped on a stray fixture. Isolate this query too. I saw no redirected commit on the new code.

9. **P2 · Reproduced · setup.py:157–170.** With only a current `build/lib/harnesslib/controls.zip`, `bdist_wheel --skip-build` passed. Pip accepted the seven-member wheel. It contained no Python modules. Importing the CLI failed. The archive matched, but the check never required the modules.

10. **P2 · Reproduced · setup.py:69–76, 89, 119–120, harnesslib/controls.py:60–64, 192–195.** Git listed precomposed `café.txt` and disk returned the decomposed spelling. The build called it untracked and suggested adding it. The first check reports only extras, and the second discards the composition hint. Report both spellings together. The helper compares only extras against missing names, so it also misses the case where one spelling agrees and a second equivalent spelling is missing.

11. **P2 · Reasoned, imports simulated · pyproject.toml:1–3, setup.py:30–33.** The declared setuptools 68 minimum does not ensure a wheel command is available. With the integrated command hidden, the fallback built successfully with `wheel` available and failed on import without it. Setuptools 68 itself was unavailable offline. Declare the fallback dependency or require a version with the command.

12. **P2 · Reproduced · proofs/installed-copy.py:171–399, proofs/controls-archive-mutations.py:209–220.** One combined mutant passed all 665 controls, all 66 mutations and all 46 build checks. Paired probes distinguished each change from the reviewed code.

| Function | Change that survived |
|---|---|
| `differs` | Compare archive bytes only for wheels. |
| `check_package` | Leave the file on read exceptions other than `SystemExit`. |
| `in_wheel`, `in_sdist` | Accept the last duplicate controls member in each format. |
| `Checked.run_command` | Allow refused commands after `build` ran. |
| `not_ours` | Ignore dotfiles when deciding emptiness. |
| `BdistWheel.run` | Skip the check with `--keep-temp` unless also skipping the build. |
| `SDist.run` | Reject only format lists containing ZIP. |
| `SDist.make_distribution` | Skip checks on kept stages. |
| `git_tracks` | Return `None` for the whole-repository query. |
| `apart` | Strip leading spaces on both sides. |
| `fresh` | Omit the inventory argument to `controls.build`. |

The last gap is testable. I stubbed `check_sources` to add a file just before returning the original list. The reviewed code stopped without writing. The mutant wrote the archive. The third verification’s line 49 also overstates what cannot be tested. Without filtering, setting `GIT_WORK_TREE` to the parent changed 2,448 results to zero.

## The eight trials

All eight faults reproduced. I found no discrepancy in the reported original outcomes. The original logs were unavailable.

| Row | 4f431e2 | Reviewed tree |
|---|---|---|
| 1 | Pip installed 572 of 664 from the second archive in `.data/purelib`. | **Closed.** Wheel rejected and removed. |
| 2 | `--bdist-dir notes --keep-temp`, `--bdist-dir .` and the sdist stage lost files, including `setup.py` with `.`. | **Partly closed.** All three direct paths protected. Findings 1, 4 and 5 remain. |
| 3 | Without Git, `--skip-build` failed and left a 572-case wheel. | **Partly closed.** Regular output removed. Findings 2 and 3 leave wrong packages. |
| 4 | `legacy = bdist_egg` built a stale 572-case egg. | **Closed for the alias.** Refused as `bdist_egg`. See finding 4 for installation. |
| 5 | ZIP caused a traceback and stayed. | **Closed.** Refused before writing. |
| 6 | With `gztar,zip` only the tarball was removed. ZIP retained the stray module. | **Closed.** Both refused before writing. |
| 7 | Grafting `fixtures/module` yielded a 664-case sdist archive and an 81-case rebuilt wheel. | **Closed.** Extra tree rejected and sdist removed. |
| 8 | A template’s `commondir` made the proof create the caller’s main branch. | **Closed for the template.** History stayed local and the caller gained no ref. See finding 8. |

## Checks that held

- Python 3.13.7 and setuptools 84.2.1 produced identical controls archives from a clone, a linked worktree and the unpacked sdist. I exercised the backend steps of `python -m build` directly. The installed ordinary wheel had 665 cases. Both editable builds omitted the archive and the installed checkout editable imported from source.
- The inherited `post-index-change` hook stayed quiet on both revisions. `apart` compared exact names. The helper recognized composition swaps in both directions and correctly excluded case and space changes. `one_spelling` separately folds case and normalization for collision detection.

## Changed documentation

- **README.md:21, 31, 38, 48, 65.** True for this branch’s counts, including twelve cases without a reason substring and increases of eleven cases and eleven mutations over v0.1.1. Line 65 still says 65 mutations, which is false. The supplied clone has no `main` ref to verify its status. I counted installed cases without repeating the full selftest.
- **README.md:42, 67, 69.** True for ordinary rechecking, removal on missing Git with regular output, direct command and alias refusals, tar-only sdist, four rounds and earlier deletion. False as blanket guarantees of exact inventory, removal, refusal of unchecked installs, staging safety and complete fixes. The review files support the chronology. The cutoff, original logs and who had read the fixes cannot be independently verified here.
- **docs/COMMANDS.md:70.** True for the proof descriptions, CI wiring and 66 expected mutation outcomes. Historical manual and CI runs cannot be verified here.
- **docs/KNOWN_LIMITS.md:30–33.** Line 30 is true about unchecked metadata contents and false about which directories qualify. Line 31 describes ordinary nonempty stages correctly. The general claim is false for finding 1, and removing the default build directory cannot clear an arbitrary custom stage. Line 32 is true for an earlier package untouched by early refusal and false as a general cleanup guarantee. Line 33 correctly describes the eight dropped variables and retained settings. Finding 6 shows how a retained setting changes the inventory.

**Do not merge. Fix findings 1–8 first and add regression checks for each before reconsidering the build guarantees.**