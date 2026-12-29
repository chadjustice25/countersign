# countersign

**One model writes. Another vendor's model countersigns. The record keeps both, on the plans you already pay for.**

`countersign` is a small command-line tool, `harness`, for running AI coding agents so that their work can be checked by someone who did not write it. It checks the work order before a model starts, runs the task's gate from outside the worker's folder, and keeps a log of checked records for sessions, attempts and reviews. It does not run the models. Python 3.11 or later, standard library only.

## What backs it

| | |
|---|---|
| **665 selftest cases** | Each has the verdict it must reach and the reason it must give. They run on macOS and Linux, on Python 3.11 and 3.13, from a checkout and from an installed copy, with the same verdicts. |
| **133 deliberate breakages** | Three mutation proofs put one fault at a time into the code. Each fault must turn the expected cases red, and does. |
| **11 outside reviews, published word for word** | Each part was read by a model from a different vendor than the one that wrote it (OpenAI's GPT-6.3 Astra, Google's Gemini 4 Carbon). Every report is in [docs/reviews](docs/reviews), beside what was done about each finding. |
| **What was not checked is said** | Known faults are listed in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md), and [How it was checked](#how-it-was-checked) names every change no outside reviewer has read. |

The reviews found real faults, some of them in the fixes for earlier findings. One fault in how the package is built took four rounds on 2026-12-29; each round's report and answer is published.

## What it does not do yet

**It does not yet tie its parts together.** Nothing in the tool forces a review to exist, compares the reviewer's vendor with the writer's, or binds a gate result to a commit. A launcher that does those three in one command is designed and not built; until then the person or the coordinating session makes the calls in order.

## What it does

| Part | Command | What it is for |
|---|---|---|
| Work orders | `harness lint` | A task is a Markdown file with a small header: what it owns, what it must not touch, its gate. Lint checks the header's fields, compares some of them with the prose, and checks the required sections and that each done-when bullet starting with `- ` has something in backticks (a few phrases for a person's own check are let through). A file named under "Read first" must exist, unless the task is finished (`merged` or `closed`). Two open tasks that own the same files get a warning. When you ask to run tasks at once (`--parallel`) that is an error, and finished tasks count too, unless the project's settings lower that check. |
| Gates | `harness gate` | Runs the task's gate against the worker's folder and gives one of three answers: PASS, FAIL, or ERROR ("could not judge"). It refuses a work order or a gate program that sits inside the worker's folder. It does not follow what the gate program then reads: a gate written as an interpreter plus a script the worker can edit is not caught, so keep the gate and what it loads out of the worker's reach. |
| Evidence log | `harness log`, `harness scoreboard` | Appends one record at a time (session start and end, task, attempt, review, usage reading), each checked against the record rules. The rules check what a record says, not who wrote it or whether it is the only one. The scoreboard reads the records back: first-try pass rate, how often a gate could not judge, plan usage. |
| Registry | `harness registry` | Which providers, models and plans this machine's settings name, and which lanes those settings allow. It reads settings; it does not test a sign-in. |
| Settings | `harness config` | The tool's five settings files each come from three layers (the tool, the project, the person). `harness config show` prints the values in effect, each with the layer it came from (private terms and the content gate's exclusions are counted, not shown). |
| Content gate | `harness content check` | Looks for a person's private terms in the files a repository tracks and, when asked (`--history`), in everything git holds. The terms live only on their machine and are never printed. It finds only the terms it is given, skips what the project excludes, folds case for ASCII letters only, and has to be run before publishing to be of use. |
| Selftest | `harness selftest` | 665 cases. Each has a verdict it must reach (pass on good input, fail on bad input, or "error" when it cannot judge) and, for all but twelve, text the reason must contain. |

The full list, with options, is in [docs/COMMANDS.md](docs/COMMANDS.md). What a work order, a gate, a log record and a settings layer must look like is in [docs/CONTRACTS.md](docs/CONTRACTS.md). How the parts are used together, one task from start to merge, is in [docs/GUIDE.md](docs/GUIDE.md). Faults that are known and not fixed, each of which needs an unusual setup, are in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md).

## Try it

```sh
git clone https://github.com/chadjustice25/countersign.git
cd countersign
bin/harness --help          # lists the commands
bin/harness selftest        # 665 cases, a few minutes
```

The tool imports nothing outside the standard library. Building the package needs setuptools; the selftest also needs git, bash, and leave to open a port on the machine's own loopback address (it makes no outside connection).

To use it from another project, install it and run `harness` there:

```sh
uv tool install .           # from the clone; or: python -m pip install .
harness selftest            # the same 665 cases, run from the installed copy
harness config show         # in your project: the settings in effect and the layer each came from
```

An installed copy carries its controls as one archive, packed from `fixtures/` when the package is built. `harness selftest` there unpacks them into a private temporary folder, checking every byte, runs them, removes the folder, and says in its result line where its controls came from. A build from a clone checks the wheel or source distribution it has made, and not only the packing on the way. The finished file is opened again and git is asked again what it tracks. Unless the file's archive is, byte for byte, what a pack of `fixtures/` gives at that moment, and the file holds nothing else that would be installed or built from but files git tracks and its own metadata, the file is removed and the build stops. A file that cannot be checked, because git will not start then, is removed as well. So the build stops if `fixtures/` holds a file git does not track or lacks one it does (a sparse checkout that leaves controls out, or the whole folder, is such a case), if an earlier build's archive would have shipped, and when git cannot be started in a clone. Edits are packed as they are. Names are compared as they are spelt. Commands that make or install a package the build cannot check (`setup.py install`, `bdist_egg` and the like) are refused, under an alias too, and a source distribution is made as `.tar.gz` only. The build removes no folder it did not make: where the folder it would put a package together in is there already and not empty, as after a build that was killed, it stops and says which folder to remove. What the check does not cover is listed in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md). In sources without `.git`, only a few usual leftovers (`.DS_Store`, `__pycache__` and the like) are noticed. Two ways of installing are not supported, because the tool refuses its own settings files when they are links: uv's `--link-mode symlink` and setuptools' `editable_mode=strict`.

## State

Version 0.1.1. This is the core of a tool built and used inside a private lab repository, imported here as one commit.

The numbers below are for version 0.1.1 (the tag `v0.1.1`), checked on 2026-12-29. The tag `v0.1.0` (2026-12-26) is older by one lint change and its two cases, and by the documents that followed the review of 2026-12-28: it has 652 cases. `main` has since gained the fix of the build's check of `fixtures/` (below), with eleven cases and eleven breakages of its own: 665 cases and 66 breakages.

| Check | Result |
|---|---|
| `bin/harness selftest`, macOS, Python 3.13 | 654 pass |
| `bin/harness selftest`, macOS, Python 3.11 | 654 pass |
| `bin/harness selftest`, Linux (GitHub's runners), Python 3.11 and 3.13 | all pass; run on every push |
| `proofs/installed-copy.py`, macOS, Python 3.11 and 3.13 | a wheel, a source distribution and a wheel built from it carry the same controls archive; installed into a fresh environment, `harness selftest` runs the same 654 cases with the same verdicts as the checkout |
| The same check on Linux, Python 3.11 | part of every push's run |
| `proofs/controls-archive-mutations.py`, macOS, and Linux with Python 3.11 | 55 breakages of the archive code, each caught by the expected cases; the Linux run is part of every push's |
| Secret scan of the whole history with a pinned gitleaks (`scripts/ci/secret-scan.sh`) | no leaks; it has ten controls of its own; run on every push |
| Windows | not run; not supported yet |

Known gaps: the launcher described above; the design document and the decision log that the contract and the code's comments point to are not published here; a settings file may hold a key the tool does not know and is told nothing.

## How it was checked

Each part of the tool was reviewed by a model from a different vendor than the one that wrote it, and each reviewer's findings were checked against the code before anything was changed. The content gate has a mutation proof: 82 deliberate breakages, each of which turns the expected controls red. The gaps closed in it on 2026-12-23 and 2026-12-26 have a proof of their own here: `proofs/content-gate-gaps-mutations.py`, 38 breakages. The scoreboard, the log and the registry have one for the faults found on those days: `proofs/scoreboard-log-registry-mutations.py`, 29 breakages. The controls archive has one too: `proofs/controls-archive-mutations.py`, 65 breakages.

**What no outside reviewer has read.** The fixes that followed the two review rounds of 2026-12-26 were not sent to a model from another vendor; the two verification files of that date in [docs/reviews](docs/reviews) say so, each for its own branch. Nor were the changes made in answer to the review of 2026-12-28, which are documents only. The fix of that review's first finding was read twice by an OpenAI model on 2026-12-29, once as first written and once after the answer to that reading; the changes made in answer to the second reading were not read to the end: a third reading was cut off by the reader's usage limit before it wrote a report. What its trials had shown by then was fixed, and nobody outside has read those fixes.

**The review before publication.** On 2026-12-28 an OpenAI model read the repository at `6756b73`, with the lint change of 2026-12-27 (`c16c2e1`), which had been merged unread. It made ten findings, among them a fault left in one of the 2026-12-26 fixes. None was fixed in code then: the documents were corrected and the faults were listed in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md). The first has been worked on since (2026-12-29), in four rounds. The build was made to hold `fixtures/` against everything git tracks. An OpenAI model read that the same day and made six findings, among them a second way to the same fault ([the report](docs/reviews/2026-12-29-build-inventory_gpt-6.3-astra.md), [what was done](docs/reviews/2026-12-29-build-inventory_verification.md)). It then read the answer and made nine more, four of them further ways to the same fault: every check so far had been made on the way to the package, and setuptools can ship something else ([the second report](docs/reviews/2026-12-29-build-inventory-second_gpt-6.3-astra.md), [what was done](docs/reviews/2026-12-29-build-inventory-second_verification.md)). All fifteen findings were checked against the code and hold. The build now checks the finished package itself. A third reading, of that change, stopped at the reader's usage limit with no report written. Its trial logs showed eight more faults, and eight breakages that every check let through. One fault was harm the change itself had added: it emptied a folder the build was told to put a wheel together in. They were fixed ([what the logs showed and what was done](docs/reviews/2026-12-29-build-inventory-third_verification.md)). Nobody outside has read those fixes, and the third reading was not finished. The other three faults are still listed. [The report](docs/reviews/2026-12-28-before-public_gpt-6.3-astra.md), word for word, and [what was done about each finding](docs/reviews/2026-12-28-before-public_verification.md).

Most of the earlier records are still in the lab repository, so they are the author's report and cannot be checked from here yet. The ones that can are in [docs/reviews](docs/reviews): the outside reviews of this repository's packaging, its README, its contract and guide, the content gate's gaps and the installed copy, word for word, with what was done about each finding.

## License

MIT; see [LICENSE](LICENSE).
