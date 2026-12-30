# The fourth reading of the build's check, and what was done (2026-12-29)

GPT-6.3 Astra (OpenAI, high reasoning effort, through `codex exec`) read `6e098c3`, the fixes for what the cut-off third reading's trials had shown. Its report is [2026-12-29-build-inventory-fourth_gpt-6.3-astra.md](2026-12-29-build-inventory-fourth_gpt-6.3-astra.md), word for word. It made twelve findings and said **do not merge**: a wheel build emptied a folder that held a person's file and shipped the file, and a failed build left a wheel with 164 of the 665 controls for pip to install.

The coordinating session (Claude) wrote the reviewed code and wrote the answer below. **Nobody outside has read the answer.**

## Whether the findings hold

All twelve hold.

| # | How it was checked before anything was changed |
|---|---|
| 1, 2, 4, 5, 7, 9 | Run by hand against the reviewed code in fresh clones, each as the report gives it. 1: `notes/` was emptied and the wheel held the person's file. 2: the wheel left in the output folder had 164 controls. 4: `notes/harnesslib/` was written. 5: `harnesslib/.controls-notes` was deleted. 7: the wheel held `other.dist-info/`. 9: the wheel held seven files and no module. |
| 3, 6, 8 | The checks written for them (below) were run against the reviewed code and failed there: a link in the output folder was written through, a file tracked as `Fixtures/…` shipped when git was told to ignore case, and the file-system monitor ran and the trace was written. |
| 10, 11 | Read in the code: the first check reported the extra names alone, and `pyproject.toml` asked for setuptools 68 while the wheel command came with 70.1. |
| 12 | Taken from the report. Each of its eleven breakages is answered in the table further down. |

## Why four rounds were not enough

The sentence the build has to keep true: **a wheel or source distribution built from a clone carries exactly the control files git tracks under `fixtures/`, with the contents the folder has, or there is no package and the build says why; and the build changes nothing that is the person's.**

Setuptools stages a package in a folder its options name, builds from another, installs into a third, and clears them. Each of the four rounds found one more option that pointed one of those at a folder of the person's, or at what an earlier build had left, and each answer put one more guard on that road: a look at the staging folder, a list of refused commands, a removal of leavings. The fourth reading walked past the guards by roads nobody had listed: a staging folder named by way of a folder that was not there, a cleanup that failed after the wheel was written, a link at the package's name, an install step added to the command line, a `setup.cfg`.

A list of roads to guard is never known to be whole. So this round the build does not guard them. It closes them.

## What the build does now

1. **It takes what a build frontend gives, and refuses the rest.** `pip` and `python -m build` run five setuptools commands and give them an output folder, a folder for metadata, and the form of a source distribution. A source distribution's own `setup.cfg` gives two version tags. That list is `TAKEN` in `setup.py`. Every other command, and every other option of any command, is refused before anything runs, whether it comes from the command line, an alias, a `setup.cfg`, or a configuration file of the person's. The message names the option and where it was set.
2. **It works in a folder of its own.** The build makes a temporary folder, builds and stages there, and removes it. The project's `build/` is neither read nor written. The command classes stop if they find themselves working anywhere else.
3. **It checks the package there, then puts it in the output folder in one step.** The finished wheel or source distribution is held against the sources while it still lies in the build's own folder. Only then is it copied into the output folder under a temporary name and renamed over the package's name, so a link there is replaced and not written through. A build that stops leaves the output folder as it was.
4. **It asks git with nothing of the caller's in the way.** Every `GIT_` variable is left out, no hook or file-system monitor runs, and git is asked for everything it tracks: the folder's files are picked out by their exact spelling in Python.

The code that looked at staging folders (`not_ours`), the list of refused commands (`UNCHECKED`), the removal of half-written archives, and the removal of a package found wrong are gone: there is nothing left for them to do.

## The twelve findings

| # | Finding | What was done | What checks it |
|---|---|---|---|
| 1 | `--bdist-dir notes/new/..` emptied `notes/` and shipped its file. | `bdist_dir` is not an option the build takes. Staging is in the build's own folder. | The option, in this form and three others, must be refused, and every file in the project and in `notes/` must be as it was. |
| 2 | A cleanup error after the wheel was written skipped the last check; pip installed 164 controls. | The wheel is written in the build's own folder and reaches the output folder only after the check. `--skip-build` is not taken, so no earlier build's archive is used. | The same refusals. A build in a project full of earlier builds' leavings must ship the fresh archive. |
| 3 | A link at the package's name was written through. | `publish`: a temporary file in the output folder, then a rename over the name. | A symbolic link and a hard link at each package's name: the package is put there whole and the file the link led to is unchanged. |
| 4 | `install_lib --install-dir notes` wrote there; a `setup.cfg` sent the staged metadata to `notes/` and a file there was deleted. | Both are refused: a command not in the list, and an option from a configuration file. | Both cases, and a configuration file named in the environment. |
| 5 | `build_py --build-lib .` deleted a file in `harnesslib/`; so did an ordinary build through a link in `build/lib`. | `build_py` on the command line is refused. Nothing is removed from any folder but the build's own. `build/lib` is not used. | The refusal; and a project whose `build/lib/harnesslib` is a link to the sources, with a note in `harnesslib/`: both packages build, and the project is as it was. |
| 6 | With `GIT_ICASE_PATHSPECS=1`, a file tracked as `Fixtures/extra.txt` was taken as tracked in `fixtures/`. | Every `GIT_` variable is dropped. No path is handed to git to match; names are filtered by exact prefix. | A build check with that index entry and that variable must stop. |
| 7 | Any `…dist-info` or `…egg-info` folder passed as metadata. | A wheel may hold the one `.dist-info` folder named for it. A source distribution may hold six named files in the project's `.egg-info` folder. | Two build checks and four checks of the last check itself. |
| 8 | The proof's first question to git ran the caller's file-system monitor and wrote a trace. | The proof asks through the build's function, and that function now runs no monitor and passes no `GIT_` variable on. | A build check with a monitor in the repository's settings and in the environment and a trace file asked for: no monitor runs, no trace is written. |
| 9 | A wheel with the archive and no modules passed. | The last check requires every module git tracks in `harnesslib/` (or, without git, every module in the sources). | The last check, asked about a wheel and a source distribution without one module. |
| 10 | A name composed another way on disk was reported as "not in git", with the advice to add it. | The message now says the name is listed with its letters composed another way and gives both spellings. Not changed: where one spelling agrees and a second, equivalent one is missing, the plain "missing" message is given. | The build's message for such a pair is asked for directly: it must say so, and must not say to add the file. |
| 11 | setuptools 68 was asked for, and the wheel command needs 70.1 or the `wheel` package. | `pyproject.toml` asks for setuptools 70.1. The fallback import is gone. | The install proof builds with that floor. |
| 12 | Eleven breakages at once passed every check. | See the next table. | |

## The reviewer's eleven breakages

| Breakage | What catches it now |
|---|---|
| `differs`: archive bytes compared for wheels only | The last check, asked about a source distribution with one byte of the archive changed, and with the archive in it twice. |
| `check_package`: the file is left on a read error | The line is gone. A package that cannot be read or checked is in the build's own folder and goes with it. |
| `in_wheel`, `in_sdist`: the last of two archives is accepted | The last check, asked about a wheel and a source distribution with the archive in twice. |
| `Checked.run_command`: refused commands allowed after `build` ran | The method is gone. Commands are looked at once, before any runs, and `build` is not one the build takes. |
| `not_ours`: dotfiles ignored | The function is gone. |
| `BdistWheel.run`: the check skipped with `--keep-temp` | `keep_temp` is not taken; a build check for it. |
| `SDist.run`: only lists containing zip refused | Two build checks, for `zip` and `gztar,zip`. |
| `SDist.make_distribution`: checks skipped on kept stages | `keep_temp` is not taken for a source distribution; a build check for it. |
| `git_tracks`: `None` for the whole-repository question | The last check, asked about a source distribution with a file git does not track. |
| `apart`: leading spaces stripped on both sides | A new control, `negative-controls-listed-space-before-name`, and a mutation. |
| `fresh`: packs without git's list | A new check, made as the report suggests: a file is put into `fixtures/` after the build has looked and before it packs, and the pack must stop and write nothing. The third verification said this could not be tested. That was wrong. |

## The session's own breakages

The session broke the new code one thing at a time and ran the build checks on each breakage. A breakage counts as caught when at least one check reports a problem.

- **A first list, stopped early:** one of the first eight survived. A source distribution allowed to carry `fixtures/` still stopped, for another reason, with the same message: the two faults (a file from `fixtures/`, a file not in git) shared one sentence, and a note the check had put in the project's `.egg-info` folder, which setuptools carries whole, tripped the second. The two faults now have a message each and a case each.
- **The full list, 45 breakages:** 42 caught. Two survivors were one line twice: the build named its staging folder separately, though the folder follows from the build folder it had already named. The line did nothing and was removed. The third was the message for a name composed another way, which had no check; it has one now.
- **After those changes:** 43 breakages, each caught. They are: the archive compared by length, not compared, or compared for wheels only; a wheel allowed any file, or any `.dist-info` folder; a source distribution allowed files from `fixtures/`, files not in git, any `.egg-info` folder, or any file in its own; stray files and missing modules let through; a missing archive let through; files outside the top folder; the last of two archives read, in each form; a package that differs let through; the wheel or the source distribution not checked; the package written through a link; the wheel written straight to the output folder; any option taken, option values not looked at, any command taken, a configuration section skipped; `skip_build`, `keep_temp`, `bdist_dir`, `plat_name`, any source form, a source distribution's `keep_temp`, `egg_base` and the editable mode each taken; the build folder not given, with the command classes' look left in (the look stops every build) and taken out (the leavings ship); the build's folder not removed; the pack not held against git's list; both kinds of source allowed at once; the composition not named; `GIT_` variables heeded, or only the ones that say where a repository is dropped; the folder matched without regard to case; the monitor allowed; the whole-repository question answered with nothing.

The 91 build checks were also run against the reviewed code (`e33cab6`): 61 fail there.

## What no check covers

- **The command classes' own look at where they work** (`BdistWheel.run`, `BuildPy.run`). It only matters if the folders the build gives itself are not applied. Taking that giving away makes the look stop the build, which the breakages show; taking the look away alone changes nothing a check can see.
- **`_remove_os_link`** in the source distribution's staging, and **`core.hooksPath`** in the question to git: neither changes an outcome today (the staging folder is on another disk than the sources only sometimes, and `git ls-files` runs no hook).

## What is still true of the build, and listed

In [docs/KNOWN_LIMITS.md](../KNOWN_LIMITS.md): the package's metadata is not checked; the build takes no setuptools options; setuptools writes in the project's `countersign.egg-info/` folder and reads an earlier build's file list back from it; a killed build leaves its folder in the system's temporary folder; git's settings files are heeded apart from hooks and the monitor; and the instant after the last check is not covered.

## Checks run

On macOS, on the working tree this file is committed with:

| Check | Result |
|---|---|
| `harness selftest`, Python 3.13.7 and 3.11.17 | 666 of 666 on each |
| `proofs/controls-archive-mutations.py` | 67 mutations, 0 wrong |
| `proofs/installed-copy.py`, Python 3.13.7 | passes; 103 steps, 91 of them the build checks |
| `proofs/installed-copy.py`, Python 3.11.17, started with `GIT_DIR`, `GIT_WORK_TREE`, `GIT_TEMPLATE_DIR`, a hooks folder and a template setting all aimed at another repository | passes; that repository is unchanged and its hook did not run |
| Content gate, tree and history | passes |
| Secret scan, full history | passes |
| The 43 breakages above | each caught |

Linux is checked by CI on the pull request.

## Changed files

`setup.py` (the command classes, `Checked`, `differs`, `publish`), `pyproject.toml` (the setuptools floor), `harnesslib/controls.py` (`git_tracks`), `proofs/installed-copy.py` (the build checks, from 46 to 91), a control and a mutation for a space before a listed name (`fixtures/module/negative-controls-listed-space-before-name`, `proofs/controls-archive-mutations.py`), `README.md`, `docs/KNOWN_LIMITS.md`, and this file with the report beside it.
