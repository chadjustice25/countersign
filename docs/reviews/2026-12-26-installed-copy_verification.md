# The review of the installed selftest: what held, and what was changed (2026-12-26)

The review is `2026-12-26-installed-copy_gemini-4-carbon-high.md`, word for word: Gemini 4 Carbon at high effort, through agy, in plan mode, of commit `3647101`. It is the first finished outside review of this change. The reviewer read the files and ran nothing (wording corrected 2026-12-28; it had said "read and ran nothing"). Its verdict was **merge after the listed fixes** (findings 1 to 7, all P2); 8 and 9 are P3. The reviewed files were the same before and after, by checksum.

The claims below were run on copies of the branch before anything was changed. **Each one run was right.**

| Finding | Shown by running it | What was changed |
|---|---|---|
| 1. Editable installs | From an unpacked source distribution the build stopped with a false reason. With `editable_mode=strict` the installed copy has no controls | An editable build packs nothing and checks what it will run from. Strict mode is named in the README as not supported: it links the settings files, which the tool refuses |
| 2. Stray files are packed | A `.DS_Store` made a control fail; a `__pycache__` ended the selftest in a traceback | A build from a clone stops when git does not track a file in `fixtures/`, ignored files too |
| 3. Stale, damaged or empty archive | All three built a wheel. A link out of `fixtures/` ended in a traceback | The archive that came with the sources is the only one used, and every byte is checked first. An archive of nothing is refused. A refusal is one plain line |
| 4. The result line | FAIL and ERROR did not say where the controls came from | Both do |
| 5. Statements about CI | Read, and right | The archive proof runs on every push now; the README names the Python version |
| 6. The archive proof | With a name no mutation has, it said PASS and exit 0 | That is an ERROR, and a part of the proof is never a PASS. Five mutations more, with a control each |
| 7. The install proof | Read, and right | It runs the installed selftest inside another repository, looks at the temporary folder and the error stream, compares the two result lines, stops a run halfway, and tries two editable builds and five builds that must stop |
| 8. In part | Inside a git hook 7 of 34 `gate-runner` controls failed, and 1 with the temporary folder inside a repository, from a checkout too. A stopped run left its folders | The selftest drops git's own settings for "which repository", looks no higher than the temporary folder, and cleans up when stopped |
| 9. In part | A file that cannot be read ended in a traceback | Refused, when packing and when unpacking. The docstring no longer claims Windows |

From the reviewer's list of cuts: 53 copies of one probe file in `fixtures/module/` are links to it now, about 16,000 lines less.

## Found beside it

One control, `content/error-history-bad-range`, failed once in CI on 2026-12-23 and passed on the same commit when run again. It had seen a file change in a test repository after a commit. Git starts its own upkeep after a commit and lets it run on, which fits, but the failure was never reproduced. The selftest now turns that upkeep off for its repositories.

## Not changed

- An installed copy puts its `site-packages` ahead of the standard library for the processes it starts.
- `pip install --target` beside a package named `fixtures` could be taken for a checkout.
- The launcher the selftest writes is not marked executable; nothing runs it that way.
- A write that fails while unpacking leaves part of the folder; the selftest removes the whole of it.
- Some checks in `controls.py` have no mutation (a path that is not text, a target that is not text, a damaged member, a folder only the source has). `docs/COMMANDS.md` says how many there are, not that they are all.
- The other cuts: a comparison that only the tests use, and the checks for an archive nobody's build would make.

## Checks after the changes

- `proofs/installed-copy.py`, macOS, Python 3.13 and 3.11: the installed copy and the checkout run the same 577 controls with the same verdicts (572 before).
- `proofs/controls-archive-mutations.py`: 55 mutations, 0 wrong.

**No outside reviewer has read these changes.**
