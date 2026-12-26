# countersign

**One model writes. Another vendor's model countersigns. The record keeps both, on the plans you already pay for.**

That line is the way of working this tool is built for. `countersign` is a small command-line tool, `harness`, that gives that way of working its parts. It does not run the models.

Today it has the parts: a check on the work order before a model starts, a gate that is run from outside the worker's folder, and a log of checked records for sessions, attempts and reviews. **It does not yet tie them together.** Nothing in the tool forces a review to exist, compares the reviewer's vendor with the writer's, or binds a gate result to a commit. A launcher that does those three in one command is designed and not built; until then the person or the coordinating session makes the calls in order.

Python 3.11 or later. The tool imports nothing outside the standard library. Building the package needs setuptools; the selftest also needs git and bash.

## What it does

| Part | Command | What it is for |
|---|---|---|
| Work orders | `harness lint` | A task is a Markdown file with a small header: what it owns, what it must not touch, its gate. Lint checks the header's fields, compares some of them with the prose, and checks the required sections and that each done-when bullet starting with `- ` has something in backticks (a few phrases for a person's own check are let through). Two tasks that own the same files get a warning, or an error when you ask to run them at once (`--parallel`), unless the project's settings turn that check off. |
| Gates | `harness gate` | Runs the task's gate against the worker's folder and gives one of three answers: PASS, FAIL, or ERROR ("could not judge"). It refuses a work order or a gate program that sits inside the worker's folder. It does not follow what the gate program then reads: a gate written as an interpreter plus a script the worker can edit is not caught, so keep the gate and what it loads out of the worker's reach. |
| Evidence log | `harness log`, `harness scoreboard` | Appends one record at a time (session start and end, task, attempt, review, usage reading), each checked against the record rules. The rules check what a record says, not who wrote it or whether it is the only one. The scoreboard reads the records back: first-try pass rate, how often a gate could not judge, plan usage. |
| Registry | `harness registry` | Which providers, models and plans this machine's settings name, and which lanes those settings allow. It reads settings; it does not test a sign-in. |
| Settings | `harness config` | The tool's five settings files each come from three layers (the tool, the project, the person). `harness config show` prints the values in effect, each with the layer it came from (private terms are counted, not shown). |
| Content gate | `harness content check` | Looks for a person's private terms in the files a repository tracks and, when asked (`--history`), in everything git holds. The terms live only on their machine and are never printed. It finds only the terms it is given, skips what the project excludes, folds case for ASCII letters only, and has to be run before publishing to be of use. |
| Selftest | `harness selftest` | 589 cases. Each has a verdict it must reach (pass on good input, fail on bad input, or "error" when it cannot judge) and, for all but twelve, text the reason must contain. |

The full list, with options, is in [docs/COMMANDS.md](docs/COMMANDS.md). What a work order, a gate, a log record and a settings layer must look like is in [docs/CONTRACTS.md](docs/CONTRACTS.md). How the parts are used together, one task from start to merge, is in [docs/GUIDE.md](docs/GUIDE.md). Faults that are known and not fixed, each of which needs an unusual setup, are in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md).

## Try it

```sh
git clone REPOSITORY-URL countersign
cd countersign
bin/harness --help          # lists the commands
bin/harness selftest        # 589 cases, a few minutes
```

To use it from another project, install it and run `harness` there:

```sh
uv tool install .           # from the clone; or: python -m pip install .
harness config show         # in your project: every setting and the layer it came from
```

An installed copy carries the tool, not its controls: the selftest runs from a clone. With uv, keep the default link mode; `--link-mode symlink` makes the tool refuse its own settings files as links.

## State

Version 0.1.0. This is the core of a tool built and used inside a private lab repository, imported here as one commit.

| Check | Result |
|---|---|
| `bin/harness selftest`, macOS, Python 3.13 | 589 pass |
| `bin/harness selftest`, macOS, Python 3.11 | 589 pass |
| `bin/harness selftest`, Linux (GitHub's runners), Python 3.11 and 3.13 | all pass; run on every push |
| Install into a fresh Python 3.11 environment (`uv pip install .`) | the command runs and finds its packaged settings |
| Secret scan of the whole history with a pinned gitleaks (`scripts/ci/secret-scan.sh`) | no leaks; it has ten controls of its own; run on every push |
| Windows | not run; not supported yet |

Known gaps: the launcher described above; the design document and the decision log that the contract and the code's comments point to are not published here; a settings file may hold a key the tool does not know and is told nothing; an installed copy cannot run the selftest.

## How it was checked

Each part of the tool was reviewed by a model from a different vendor than the one that wrote it, and each reviewer's findings were checked against the code before anything was changed. The content gate has a mutation proof: 82 deliberate breakages, each of which turns the expected controls red. The gaps closed in it on 2026-12-23 and 2026-12-26 have a proof of their own here: `proofs/content-gate-gaps-mutations.py`, 38 breakages. The scoreboard, the log and the registry have one for the faults found on those days: `proofs/scoreboard-log-registry-mutations.py`, 29 breakages.

Most of those records are still in the lab repository, so they are the author's report and cannot be checked from here yet. The first one that can is in [docs/reviews](docs/reviews): the outside review of this repository's packaging and of this README, word for word, with what was done about each finding.
