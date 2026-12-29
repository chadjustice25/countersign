# The last review of the installed selftest: what held, and what was changed (2026-12-26)

The review is `2026-12-26-installed-copy-second_gemini-4-carbon-high.md`, word for word: Gemini 4 Carbon at high effort, through agy, in plan mode, of the fixes at commit `57965b1`. The reviewer read the files and ran nothing (wording corrected 2026-12-28; it had said "read and ran nothing"). Its verdict was **merge after the listed fixes** (findings 1 to 5, P2; 6 and 7, P3). The reviewed files were the same before and after, by checksum.

It came in two parts. The first run ended without a report: the reviewer asked for a command that a run without a person cannot approve. The same conversation was resumed and asked for the report alone.

The owner's rule for this round: what can happen in everyday use is fixed, what needs an unusual setup is listed in [KNOWN_LIMITS.md](../KNOWN_LIMITS.md), and no further review follows before the release.

Each claim marked "run" was tried on a copy of `57965b1` before anything was changed.

| Finding | What running it showed | What was done |
|---|---|---|
| 1. Git's refusal is taken for "nothing untracked" | Right. With a clone git will not read, and with a source download, a `.DS_Store` was packed without a word. The nested repository it names does stop the build | The build stops and gives git's reason. A few usual leftovers are refused by name where there is no git to ask. The README says which case is which |
| 2. A partial archive passes | Right. With two groups deleted the package was built, and its selftest passed on 461 controls | A build from a clone stops when a tracked control is gone. Edited ones are packed on purpose: a person who works on the controls builds with them. A source download that lacks some is a known limit |
| 3. The blocked-port line does not say where the controls came from | Right | It does |
| 4. A stopped run leaves things behind | Right on both. Stopped in the `module` group: 2 folders with up to 4,804 files. Stopped in `gate-runner`: a gate still running | One temporary folder holds all others, those of child processes too. A gate ends with its runner. **The same held for `harness gate` itself, which the review does not say:** Ctrl-C or SIGTERM left a project's gate running with nobody to time it out. Both are fixed |
| 5. `site-packages` ahead of the standard library | Right. With an `enum.py` beside the installed package the command worked and its selftest did not | Last on the path now, as for any installed package |
| 6. Editable builds and the install proof | Right that an editable build passes over an empty `fixtures/` and a missing `bin/harness`; the selftest is then an ERROR, not a PASS | Known limit. The proof no longer starts on a checkout whose own build would stop. It still builds editable wheels and does not install them |
| 7. Ctrl-C in the mutation proof; statements about CI | **Not right** about Ctrl-C: one ended the proof in 0.9 seconds, because `Executor.map` cancels what has not started. Right about the README row and the CI step's name | Both say what runs where |

## Checks after the changes

- `harness selftest`: 652 controls (648 before), all as expected on Python 3.13 and 3.11, macOS. The four new ones fail on the code of `57965b1`.
- `proofs/installed-copy.py`, Python 3.13 and 3.11: PASS, with three more builds that must stop and a second place to stop a run.
- `proofs/controls-archive-mutations.py`: 55 breakages, 0 wrong. The content gate's (38) and the scoreboard's proof: 0 wrong.
- Installed beside a false `enum.py`, `argparse.py` and `pathlib.py`: the `module` and `registry` groups pass.
- Stopped at 17 moments with each signal, and twice more while a gate's own `sleep` was alive: no folder and no process left.

**No outside reviewer has read these changes.**
