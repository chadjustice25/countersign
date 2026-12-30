# The fifth reading of the build's packaging steps, and what was done (2026-12-29)

GPT-6.3 Astra (OpenAI, high reasoning effort, through `codex exec`) read `e0dcc7f`, the build's packaging steps as written anew after the fourth reading. The run ended after three minutes, stopped by OpenAI's content filter and not by a usage limit, with no final message. The report file it had been asked to keep as it went held five findings and the line "Hold the merge". It is [2026-12-29-build-inventory-fifth_gpt-6.3-astra.md](2026-12-29-build-inventory-fifth_gpt-6.3-astra.md), word for word.

So this was part of a reading. The brief had six parts, and the report covers the first (break one of three sentences the build must keep true). Nothing is known of what the reviewer would have said on the other five.

The coordinating session (Claude) wrote the reviewed code and wrote the answer below. **Nobody outside has read the answer.**

## Whether the findings hold

All five hold. Each was run by hand against the reviewed code in a fresh clone before anything was changed.

| # | The finding | What the run showed |
|---|---|---|
| 1 | `dist_info --keep-egg-info`, the command a frontend runs for the metadata alone, deletes folders in the project | Run with no folder named, it removed a note in `countersign-0.1.1.dist-info/` and one in `countersign.egg-info.__bkp__/`, and exited 0. |
| 2 | A `[tool.setuptools.data-files]` line in `pyproject.toml` whose destination climbs out of the staging folder overwrites a file elsewhere | The build replaced a person's older `README.md` beside the build's temporary folder with the project's, and exited 0. (A first try did not show it: setuptools overwrites only a file older than its source, and the file was newer.) |
| 3 | With `countersign.egg-info` a link, and a file in it a hard link, a wheel build writes through both | The person's text became the console-script declaration, and five files were written in the folder the link led to. The folder link had been listed as a known limit; the hard link had not. |
| 4 | Files of the person's ship under the wheel's metadata folder | A file in `countersign.egg-info/` and an untracked `NOTICE-private` beside the sources were both in the wheel. With `--dist-info-dir` naming a folder that held only a person's file, the wheel had that file and no `METADATA`. |
| 5 | Two packages asked for in one run: the first is in the output folder before the second is checked | The wheel replaced an earlier file of its name, then the source distribution failed its check and the run exited 1. |

## Why the fifth round was not enough

The fifth round gave the build a folder of its own and refused every option that names another. Three things were left outside that folder:

- **The project's `countersign.egg-info/`.** Setuptools writes in it on every build and ships what it finds there. It was listed as a known limit and left shared.
- **The one frontend command that was not rewritten.** `dist_info` was taken as setuptools gives it. Where it makes the metadata it clears three folders by their names.
- **`pyproject.toml`.** The options were looked at; the file that says what the package is was not. A line there can add files that are installed outside the package, and their destination is a path.

And one thing was assumed that the command line does not promise: that a run makes one package.

## What the build does now

- **One command a run.** A frontend asks for one. Two stop the build before anything is made.
- **The metadata alone is made in the build's own folder** and then copied into the folder the frontend named, where nothing is replaced: if that folder already holds a folder of either name, the build stops. `dist_info` with no folder named is refused.
- **The project's `countersign.egg-info/` must be a plain folder** holding only the six files setuptools writes there, each a plain file with one name. A link, a hard link or any other file stops the build before setuptools touches the folder.
- **A wheel's metadata folder may hold seven named files** (`METADATA`, `WHEEL`, `RECORD`, `entry_points.txt`, `top_level.txt`, and the licence in either place setuptools has put it) and must hold the first three.
- **What `pyproject.toml` could add that the last check does not look for is refused:** files installed outside the package (`data-files`, scripts, single modules, extensions), a second package, package data listed at a path outside `harnesslib/`, and a command class other than this file's.

## The boundary, written down

The build trusts two files: `setup.py` and `pyproject.toml`. They are its own instructions, and an edit to either is an edit to the build. It does not trust the rest of the checkout, the output folder, the environment, the command line or the person's configuration files. The three sentences of the fifth brief stand with that boundary stated:

1. A package the build puts in the output folder is what git tracks: the package's modules, the controls archive byte for byte, and metadata setuptools wrote.
2. A build that stops leaves the output folder as it was.
3. A build writes in a folder it made, in the project's `countersign.egg-info/` (only while that is a plain folder of setuptools' files), and in the folder the frontend named (one file, or the metadata where nothing is replaced).

Six rounds on one fault ended on this: until the boundary was written down, every reader found something on the far side of wherever the last fix had stopped.

## The checks

The install proof's build checks went from 91 to 111. Run against the reviewed code (`e0dcc7f`), 22 of the 111 fail and 89 pass.

| Check, on the answer | Result |
|---|---|
| Every standard build route (`pip wheel`, `pip install`, `python -m build`, an editable install; a wheel and a source distribution from an unpacked source distribution) | builds; nothing made in the project but `countersign.egg-info/` |
| The five findings, run again as the report gives them | each stops with one line; the person's files as they were |
| Selftest, Python 3.13.7 and 3.11.17 | 666 of 666 on each |
| Mutation proof of the controls archive | 67 mutations, 0 wrong |
| Install proof, Python 3.13.7 | passes, 123 steps, 111 of them build checks |
| Install proof, Python 3.11.17, started with git's variables, a hooks folder and a template aimed at another repository | passes, 123 steps; that repository unchanged, its hook did not run |
| Content gate over the tree; secret scan over the history | pass |

**Breakages.** The session broke the build's code one line at a time, 59 ways (the 43 of the fifth round and 16 for this one), and ran the build checks on each. 58 were caught. The one that was not: with the look at the project's metadata folder weakened to allow a symbolic link to a file, no check noticed. A check was added. Its first version passed for the wrong reason (the link's target had two names, so the look for hard links caught it); the second uses a file with one name, and fails on the broken code and passes on the whole.

No selftest control and no mutation was added in this round: the changes are all in the build script, which the install proof covers and the selftest does not.

## What no check covers

- **The instant between the look at `countersign.egg-info/` and setuptools' writing in it.** A link put there in that instant is written through.
- **What `METADATA` says.** The wheel's metadata folder is checked by its file names, not their contents.
- **Parts 2 to 6 of the fifth brief** (the twelve earlier findings read against the new code, builds that should still work, the question to git, each function broken in turn, the documents). The reader was stopped before reporting on them. The session's own runs of those parts are above; no outside reader's are.
