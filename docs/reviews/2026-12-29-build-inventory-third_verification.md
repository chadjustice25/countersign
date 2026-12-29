# The third reading of the build's check: cut off, and what its logs showed (2026-12-29)

**There is no third report.** GPT-6.3 Astra (OpenAI, high reasoning effort, through `codex exec`) was given `2026-12-29-build-inventory-third_brief.md` and the change `4f431e2`, the answer to its second reading. After 117,634 tokens it reached its plan's usage limit and stopped, with its trials run and no report written. So this file is not an answer to a review. It is what the coordinating session (Claude) read out of the reviewer's trial scripts and their output, which the run left behind, and what it then changed. The reviewer's own words survive in two interim notes only, given below. The log of the run is kept outside the repository; it is 5,300 lines of commands and output with one machine's paths all through it.

**Nobody outside has read the changes described here, and the third reading was not finished.** A trial whose output the session misread, or a finding the reviewer had in mind and had not yet written a trial for, is not in this file.

## The reviewer's two notes

> I reproduced a successful wheel build that installed only 572 of 664 controls. Pip copied a second archive from the wheel's `.data/purelib` directory over the one the build checked. I also confirmed that `--keep-temp` can still delete unrelated files before staging begins.

> The original inherited-hook trial passed. A separate Git template trial showed that the proof can still commit to another repository. I verified the branch change in a disposable repository and am checking which Git settings the proof needs to isolate.

## The sentence, and where the last answer fell short of it

**A wheel or source distribution built from a clone carries exactly the control files git tracks under `fixtures/`, with the contents the folder has, or there is no package and the build says why.**

The last answer checked the finished package, and checked one place in it: the archive in `harnesslib/`. A package is more than that place. A wheel can carry a second copy that the installer puts over the first, and a source distribution can carry files a later build packs from. And "there is no package" was kept only when the check could be made: where it could not, the package stayed. The same answer also removed folders to make a build work, and the folders were not always the build's own.

## What the trials showed, and what was done

Each row was reproduced by the reviewer's trial and again by the session before anything was changed.

| # | What the trial showed | What was done |
|---|---|---|
| 1 | **A wheel that installs 572 of 664 controls.** An archive left under `build/lib/<name>.data/purelib/harnesslib/` goes into the wheel beside the checked one, and pip unpacks it over the package. | A wheel may hold `harnesslib/` and its `.dist-info` folder and nothing else (`differs` in `setup.py`). |
| 2 | **The build removed somebody's files.** The last answer cleared the folder a package is put together in. With `--bdist-dir notes`, with a folder named like the source distribution's, with the source folder itself, the files there were lost. | The build removes no folder it did not make. Where the folder is there already and not empty it stops and names it (`not_ours`), before setuptools copies into it and, afterwards, removes it. A staging folder a killed build left is such a folder: the next build stops until `build/` is removed. |
| 3 | **A wrong wheel left behind.** With `--skip-build` and no git on the `PATH`, the last check could not ask git, stopped, and left the wheel with an old archive in the output folder. | A package that cannot be checked is removed like one that fails the check (`check_package` removes it on any error, then stops). |
| 4 | **`bdist_egg` under another name.** An alias in `setup.cfg` (`legacy = bdist_egg`) with `--skip-build` made an egg with an old archive: the refusal looked for the command's name on the command line. | The refusal is made where setuptools runs a command, after aliases are resolved (`Checked.run_command`), so it holds for a command another command runs as well. |
| 5 | **A source distribution as `.zip`** ended in a traceback, and the zip, which the check cannot read, stayed. | A source distribution is made as `.tar.gz` only; another form is refused before anything is made. |
| 6 | **Two forms at once.** When the first archive failed the check it was removed and the second, with the same fault, stayed. | The same refusal: one form, so one archive. |
| 7 | **A wheel with 81 of 664 controls, by way of a source distribution.** A `MANIFEST.in` that names part of `fixtures/` puts that part in the source distribution beside the whole archive. A wheel built from it has no git to ask, finds a `fixtures/` folder, and packs it. | A source distribution may hold files git tracks and what setuptools writes, and nothing from `fixtures/`. And sources without `.git` that have both a `fixtures/` folder and an archive stop the build: nothing says which holds the controls. |
| 8 | **The proof could commit into another repository.** With `GIT_TEMPLATE_DIR` naming a template that holds a `commondir` file, the repository the proof makes keeps its history in a repository of the caller's, and the proof's commit lands there. | The proof drops every `GIT_` variable, leaves the person's and the machine's git settings out, makes its repositories from no template, and stops unless a new repository keeps its history in its own folder. |
| 9 | **Eight breakages that every check let through** (below). | Seven now turn a check red. One is said, below, to have none. |

Row 2 is harm that the answer to the second reading added. The reviewer's brief asked whether the new code could do harm because the session could not rule it out; it could not rule it out because it had not tried.

## The eight breakages

The reviewer broke the reviewed code in eight places at once, and the 664 controls, the 65 mutations and the build checks all passed.

| Breakage | What catches it now |
|---|---|
| The archive is compared by its length only | A build check: a wheel whose archive has the right length and one byte changed. |
| `fresh` packs without git's list | **Nothing.** The list was checked a moment before, in `check_sources`; the second look matters only when a file appears between the two. No check makes that happen. |
| Only the first half-written archive of a killed build is removed | A build check with two of them. |
| A build told to keep its staging folder skips the last check | A build check: `--skip-build --keep-temp` over an old archive. |
| Only the first of several source archives is checked | The refusal of any form but `.tar.gz`, and a build check for it. |
| `install_lib` taken out of the refused commands | A build check for each of the six refused commands. |
| `GIT_INDEX_FILE` heeded | A build check: an index named in the environment that tracks a stray file. One more for `GIT_DIR`. The other six variables do not change what `git ls-files` lists from the build's folder, so no check can tell whether they are dropped. |
| Names lose the spaces around them before they are compared | A new control, `negative-controls-listed-space-after-name`, and a mutation. |

Beyond those eight, the session broke the new code in twenty places, one at a time: each line named in the table above, each of the six refused commands, each of the two git variables that matter, the comparison of the archive, the removal of a package that cannot be checked, and the look at each staging folder. Each of the twenty turns at least one build check red.

## Parts of the brief with nothing in the log

- **The nine answers to the second review** (part 1 of the brief): the reviewer's trials repeated its earlier reproductions; the log shows the build checks of the reviewed code passing, and no trial in which one of the nine came back as first reported. There is no table from the reviewer.
- **The comparison of names** (part 4): the trials ran, with composed and decomposed names and with letter case, and the output shows each message as the code means it. No fault is visible in them.
- **The documents** (part 7): no trial, and no note.

## Changed files

`setup.py`, `harnesslib/controls.py` (`git_tracks` can list everything git tracks), `proofs/installed-copy.py` (46 build checks where there were 26), `proofs/controls-archive-mutations.py` (66), one control and the shared probe, `README.md`, `docs/COMMANDS.md`, `docs/KNOWN_LIMITS.md` (four entries). The numbers are in the commit message.
