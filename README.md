# countersign

**One model writes. Another vendor's model countersigns. The record keeps both, on the plans you already pay for.**

`countersign` is a small command-line tool, `harness`, that AI coding sessions work inside. It does not run the models. It checks the work order before a model starts, judges the result with a gate the model cannot edit, and writes down what happened, so that "the agent says it passed" becomes "this gate passed at this commit, and a model from another vendor reviewed it".

Python 3.11 or later, standard library only. No dependencies to install or audit.

## What it does

| Part | Command | What it is for |
|---|---|---|
| Work orders | `harness lint` | A task is a Markdown file with a small header: what it owns, what it must not touch, its gate. Lint checks the header, that the header and the prose agree, the required sections and the done-when commands, and that two tasks meant to run at once do not own the same files. |
| Gates | `harness gate` | Runs the task's gate against the worker's folder and gives one of three answers: PASS, FAIL, or ERROR ("could not judge"). A gate inside the worker's reach is refused. |
| Evidence log | `harness log`, `harness scoreboard` | Appends one checked record per session, attempt, review and usage reading. The scoreboard reads them back: first-try pass rate, how often a gate could not judge, plan usage. |
| Registry | `harness registry` | Which providers, models and plans exist on this machine, and which can run here. |
| Settings | `harness config` | Every setting comes from three layers (the tool, the project, the person), and the tool shows which layer each value came from. |
| Content gate | `harness content check` | Keeps a person's private terms out of what is published. The terms live only on their machine and are never printed. |
| Selftest | `harness selftest` | 517 controls. Each check is shown to pass on good input, fail on bad input, and say "error" when it cannot judge. |

The full list, with options, is in [docs/COMMANDS.md](docs/COMMANDS.md).

## Try it

```sh
git clone <this repository's URL> countersign
cd countersign
bin/harness                 # lists the commands
bin/harness selftest        # 517 controls, about three minutes
```

To use it from another project, install it and run `harness` there:

```sh
uv tool install .           # from the clone; or: python -m pip install .
harness config check        # in your project: every setting and where it came from
```

An installed copy carries the tool, not its controls. The selftest runs from a clone.

## State

Version 0.1.0. This is the core of a tool built and used inside a private lab repository, imported here as one commit.

What has been run, and what has not:

| Check | Result |
|---|---|
| `bin/harness selftest`, macOS, Python 3.13 | 517 controls pass |
| `bin/harness selftest`, macOS, Python 3.11 | 517 controls pass |
| Install into a fresh Python 3.11 environment (`uv pip install .`) | the command runs and finds its packaged settings |
| `bin/harness selftest`, Linux (GitHub's runners), Python 3.11 and 3.13 | 517 controls pass, on every push |
| Windows | not run; not supported yet |

Known gaps: the contracts and design documents the code's comments point to are not published here yet; the settings check accepts a setting name it does not know; the launcher that starts a worker, judges it and records the review in one command is designed but not built.

## How it was checked

Each part of the tool was reviewed by a model from a different vendor than the one that wrote it, and each reviewer's findings were checked against the code before anything was changed. The fixes made after the latest reviews, and this repository's packaging change, have not been reviewed yet. The content gate has a mutation proof: 82 deliberate breakages, each of which turns the expected controls red. Those records are in the lab repository and will be published here with the documents.
