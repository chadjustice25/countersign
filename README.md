# countersign

**One model writes. Another vendor's model countersigns. The record keeps both, on the plans you already pay for.**

`countersign` is a small command-line tool, `harness`, for running AI coding agents so that their work can be checked by someone who did not write it. It checks the work order before a model starts, runs the task's gate from outside the worker's folder, and keeps a log of checked records for sessions, attempts and reviews. It does not run the models. Python 3.11 or later, standard library only.

## What backs it

| | |
|---|---|
| **720 selftest cases** | Each has the verdict it must reach and the reason it must give. They run on macOS and Linux, on Python 3.11 and 3.13, from a checkout and from an installed copy, with the same verdicts. |
| **134 deliberate breakages** | Three mutation proofs put one fault at a time into the code. Each fault must turn the expected cases red, and does. |
| **16 outside reviews, published word for word** | Each part was read by a model from a different vendor than the one that wrote it (OpenAI's GPT-6.3 Astra, Google's Gemini 4 Carbon). Every report is in [docs/reviews](docs/reviews), beside what was done about each finding. One was stopped partway on the reader's side and is published as far as it got. |
| **What was not checked is said** | Known faults are listed in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md), and [How it was checked](#how-it-was-checked) names every change no outside reviewer has read. |

The reviews found real faults, some of them in the fixes for earlier findings. One fault in how the package is built took six rounds on 2026-12-29, and the last of them has not been read by anyone outside; each round's report and answer is published.

## What it does not do yet

**It does not yet tie its parts together.** Nothing in the tool forces a review to exist, compares the reviewer's vendor with the writer's, or binds a gate result to a commit. A launcher that does those three in one command is designed and not built; until then the person or the coordinating session makes the calls in order.

## What it does

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/way-of-working-dark.svg">
  <img src="docs/img/way-of-working-light.svg" alt="Nine calls, from a written work order to a closed session, in four columns: a person or their session, the tool's commands, models, and the evidence log. The session writes the work order, and harness lint checks it before a model starts. A person says go, and harness log start writes the session's start to the log. The session starts the writer, one vendor's model, in its own worktree. It runs harness gate from outside the worker's folder; on FAIL the writer retries with the gate's reason. harness log attempt writes the attempt to the log. The session sends the work to a reviewer, another vendor's model, checks each finding against the code and writes the answer, and harness log append writes the review to the log. A person merges. harness log end writes the session's end, and harness scoreboard reads the log back.">
</picture>

The calls, in order. A person or the session they talk to makes each one; six of the nine are commands of the tool, and four of those write a record.

| Part | Command | What it is for |
|---|---|---|
| Work orders | `harness lint` | A task is a Markdown file with a small header: what it owns, what it must not touch, its gate. Lint checks the header's fields, compares some of them with the prose, and checks the required sections and that each done-when bullet starting with `- ` has something in backticks (a few phrases for a person's own check are let through). A file named under "Read first" must exist, unless the task is finished (`merged` or `closed`). Two open tasks that own the same files get a warning. When you ask to run tasks at once (`--parallel`) that is an error, and finished tasks count too, unless the project's settings lower that check. |
| Gates | `harness gate` | Runs the task's gate against the worker's folder and gives one of three answers: PASS, FAIL, or ERROR ("could not judge"). It refuses a work order or a gate program that sits inside the worker's folder. It does not follow what the gate program then reads: a gate written as an interpreter plus a script the worker can edit is not caught, so keep the gate and what it loads out of the worker's reach. |
| Evidence log | `harness log`, `harness scoreboard` | Appends one record at a time (session start and end, task, attempt, review, usage reading), each checked against the record rules. The rules check what a record says, not who wrote it or whether it is the only one. The scoreboard reads the records back: first-try pass rate, how often a gate could not judge, plan usage. |
| Registry | `harness registry` | Which providers, models and plans this machine's settings name, and which lanes those settings allow. It reads settings; it does not test a sign-in. |
| Settings | `harness config` | The tool's five settings files each come from three layers (the tool, the project, the person). `harness config show` prints the values in effect, each with the layer it came from (private terms and the content gate's exclusions are counted, not shown). |
| Content gate | `harness content check` | Looks for a person's private terms in the files a repository tracks and, when asked (`--history`), in everything git holds. The terms live only on their machine and are never printed. It finds only the terms it is given, skips what the project excludes, folds case for ASCII letters only, and has to be run before publishing to be of use. |
| Selftest | `harness selftest` | 720 cases. Each has a verdict it must reach (pass on good input, fail on bad input, or "error" when it cannot judge) and, for all but twelve, text the reason must contain. |

<details>
<summary>Diagram: how a record gets into the evidence log, and what the scoreboard reads back</summary>

```mermaid
flowchart TB
  subgraph write["harness log"]
    s["start, end<br/>the session"]
    t["append<br/>a task, a review"]
    a["attempt<br/>takes the gate's result"]
    u["reading, override<br/>plan usage,<br/>on a person's word"]
    s ~~~ a
    t ~~~ u
  end
  rules{"Does the record pass<br/>the record rules and<br/>the session's order?"}
  no(["Nothing is written"])
  file[("One file per session,<br/>per person, per project.<br/>One record per line")]
  board{{"harness scoreboard<br/>reads every file"}}
  o1["First-try pass rate,<br/>by model, effort<br/>and task type"]
  o2["How often a gate<br/>could not judge"]
  o3["Kill rules, and the<br/>times work went on<br/>past one"]
  o4["Plan usage against<br/>its pace line"]
  write --> rules
  rules -- "no" --> no
  rules -- "yes" --> file --> board
  board --> o1 & o2 & o3 & o4
```

One record is written at a time. The rules check what a record says, not who wrote it or whether it is the only one.

</details>

The full list, with options, is in [docs/COMMANDS.md](docs/COMMANDS.md). What a work order, a gate, a log record and a settings layer must look like is in [docs/CONTRACTS.md](docs/CONTRACTS.md). How the parts are used together, one task from start to merge, is in [docs/GUIDE.md](docs/GUIDE.md). Faults that are known and not fixed, each of which needs an unusual setup, are in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md).

## Try it

```sh
git clone https://github.com/chadjustice25/countersign.git
cd countersign
bin/harness --help          # lists the commands
bin/harness selftest        # 720 cases, a few minutes
```

The tool imports nothing outside the standard library. Python 3.11 or later. Building the package needs setuptools 70.1 or later, which `pip` fetches; the selftest also needs git, bash, and leave to open a port on the machine's own loopback address (it makes no outside connection).

To use it from another project, install it and run `harness` there:

```sh
uv tool install .           # from the clone; or: python -m pip install .
harness selftest            # the same 720 cases, run from the installed copy
harness config show         # in your project: the settings in effect and the layer each came from
```

An installed copy carries its controls as one archive, packed from `fixtures/` when the package is built. `harness selftest` there unpacks them into a private temporary folder, checking every byte, runs them, removes the folder, and says in its result line where its controls came from. A build from a clone checks the wheel or source distribution it has made, and not only the packing on the way. It builds in a temporary folder of its own, opens the finished file again and asks git again what it tracks. The file is put in the output folder only if its archive is, byte for byte, what a pack of `fixtures/` gives at that moment, it has every module of the package, and it holds nothing else that would be installed or built from but files git tracks and the metadata files setuptools writes. Otherwise the build stops and the output folder is as it was. So the build stops if `fixtures/` holds a file git does not track or lacks one it does (a sparse checkout that leaves controls out, or the whole folder, is such a case), and when git cannot be started in a clone or will not say. Edits are packed as they are. Names are compared as they are spelt. The build takes an output folder and nothing else, which is what `pip` and `python -m build` give it, and makes one package a run. Every other setuptools command and option is refused (`setup.py install`, `bdist_egg`, `--skip-build`, `--bdist-dir` and the like), from the command line, an alias, a `setup.cfg` or a configuration file of the person's: each of them sends setuptools to stage in, build from, install into or clear some other folder. A source distribution is made as `.tar.gz` only. The build trusts its own two files, `setup.py` and `pyproject.toml`: an edit to either is an edit to the build. It trusts nothing else. In the project it writes only in `countersign.egg-info/`, as setuptools does, and stops unless that is a plain folder of the files setuptools writes there. What the check does not cover is listed in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md). In sources without `.git`, only a few usual leftovers (`.DS_Store`, `__pycache__` and the like) are noticed. Two ways of installing are not supported, because the tool refuses its own settings files when they are links: uv's `--link-mode symlink` and setuptools' `editable_mode=strict` (the build refuses the second).

## State

Version 0.1.3. This is the core of a tool built and used inside a private lab repository, imported here as one commit.

The numbers below are for version 0.1.3 (the tag `v0.1.3`), checked on 2026-12-30. It differs from `v0.1.2` by the fixes of the three lint faults the review of 2026-12-28 found (see below), with 54 cases of their own. Earlier tags: `v0.1.2` (2026-12-29) has 666 cases and differs from `v0.1.1` by the fix of the build's check of `fixtures/`, the first of that review's four code faults; `v0.1.1` (2026-12-29) has 654 cases; `v0.1.0` (2026-12-26) has 652 and is older by one lint change and by the documents that followed that review.

| Check | Result |
|---|---|
| `bin/harness selftest`, macOS, Python 3.13 | 720 pass |
| `bin/harness selftest`, macOS, Python 3.11 | 720 pass |
| `bin/harness selftest`, Linux (GitHub's runners), Python 3.11 and 3.13 | all pass; run on every push |
| `proofs/installed-copy.py`, macOS, Python 3.11 and 3.13 | a wheel, a source distribution and a wheel built from it carry the same controls archive; installed into a fresh environment, `harness selftest` runs the same 720 cases with the same verdicts as the checkout. The proof also makes 111 checks of the build itself: builds that must stop with one plain line, and builds that must ship the fresh archive and leave a person's files alone |
| The same check on Linux, Python 3.11 | part of every push's run |
| `proofs/controls-archive-mutations.py`, macOS, and Linux with Python 3.11 | 67 breakages of the archive code, each caught by the expected cases; the Linux run is part of every push's |
| Secret scan of the whole history with a pinned gitleaks (`scripts/ci/secret-scan.sh`) | no leaks; it has ten controls of its own; run on every push |
| Windows | not run; not supported yet |

Known gaps: the launcher described above; what lint cannot tell from a work order's text, listed in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md) (it is not a Markdown renderer); the design document and the decision log that the contract and the code's comments point to are not published here; a settings file may hold a key the tool does not know and is told nothing.

## How it was checked

Each part of the tool was reviewed by a model from a different vendor than the one that wrote it, and each reviewer's findings were checked against the code before anything was changed. The content gate has a mutation proof: 82 deliberate breakages, each of which turns the expected controls red. The gaps closed in it on 2026-12-23 and 2026-12-26 have a proof of their own here: `proofs/content-gate-gaps-mutations.py`, 38 breakages. The scoreboard, the log and the registry have one for the faults found on those days: `proofs/scoreboard-log-registry-mutations.py`, 29 breakages. The controls archive has one too: `proofs/controls-archive-mutations.py`, 67 breakages.

<details>
<summary>Diagram: how a mutation proof works</summary>

```mermaid
flowchart TB
  code["A copy of the code"]
  fault["One deliberate fault<br/>is put into it"]
  run{{"The cases are run<br/>on the broken copy"}}
  q{"Did exactly the<br/>expected cases<br/>turn red?"}
  ok["This fault is caught"]
  pass(["Every fault was caught:<br/>the proof passes"])
  fail(["The proof fails"])
  code --> fault --> run --> q
  q -- "yes" --> ok
  q -- "no" --> fail
  ok -- "the next fault,<br/>one at a time" --> fault
  ok -- "none left" --> pass
```

A mutation proof tests the cases themselves. It passes only when every planted fault turns exactly its expected cases red; a fault the cases did not notice would fail it.

</details>

**What no outside reviewer has read.** The fixes that followed the two review rounds of 2026-12-26 were not sent to a model from another vendor; the two verification files of that date in [docs/reviews](docs/reviews) say so, each for its own branch. Nor were the changes made in answer to the review of 2026-12-28, which are documents only. The fix of that review's first finding was read twice by an OpenAI model on 2026-12-29, once as first written and once after the answer to that reading; a third reading was cut off by the reader's usage limit before it wrote a report, and a fourth read the fixes for what the third's trials had shown. The fourth said not to merge. The build's packaging steps were then written anew. A fifth reading, of that, was stopped by the reader's content filter after three minutes, with five findings in its report file and five of the brief's six parts not reported on. Nobody outside has read the answer to those five. The diagrams added on 2026-12-30, here and in the guide and the known limits, were not sent to a model from another vendor either: the session that drew them checked each against these documents, and the author judged them by eye.

**The review before publication.** On 2026-12-28 an OpenAI model read the repository at `6756b73`, with the lint change of 2026-12-27 (`c16c2e1`), which had been merged unread. It made ten findings, among them a fault left in one of the 2026-12-26 fixes. None was fixed in code then: the documents were corrected and the faults were listed in [docs/KNOWN_LIMITS.md](docs/KNOWN_LIMITS.md). The first has been worked on since (2026-12-29), in six rounds. The build was made to hold `fixtures/` against everything git tracks. An OpenAI model read that the same day and made six findings, among them a second way to the same fault ([the report](docs/reviews/2026-12-29-build-inventory_gpt-6.3-astra.md), [what was done](docs/reviews/2026-12-29-build-inventory_verification.md)). It then read the answer and made nine more, four of them further ways to the same fault: every check so far had been made on the way to the package, and setuptools can ship something else ([the second report](docs/reviews/2026-12-29-build-inventory-second_gpt-6.3-astra.md), [what was done](docs/reviews/2026-12-29-build-inventory-second_verification.md)). All fifteen findings were checked against the code and hold. The build now checks the finished package itself. A third reading, of that change, stopped at the reader's usage limit with no report written. Its trial logs showed eight more faults, and eight breakages that every check let through. One fault was harm the change itself had added: it emptied a folder the build was told to put a wheel together in. They were fixed ([what the logs showed and what was done](docs/reviews/2026-12-29-build-inventory-third_verification.md)). A fourth reading, of those fixes, made twelve findings and said not to merge: an option naming a folder by way of one that was not there got past the look at the staging folder, and the build emptied a person's folder again ([the fourth report](docs/reviews/2026-12-29-build-inventory-fourth_gpt-6.3-astra.md), [what was done](docs/reviews/2026-12-29-build-inventory-fourth_verification.md)). Four rounds had each guarded one more road into a folder that is not the build's. The fifth closes the roads: the build works in a temporary folder of its own, refuses every setuptools command and option but the ones `pip` and `python -m build` give, and puts a package in the output folder only after checking it. A fifth reading, of that change, was stopped by the reader's content filter with five findings written and no final message: three things had been left outside the build's own folder (the project's `countersign.egg-info/`, the frontend's command for the metadata alone, and what `pyproject.toml` can add), and a run could make two packages ([the fifth report, as far as it got](docs/reviews/2026-12-29-build-inventory-fifth_gpt-6.3-astra.md), [what was done](docs/reviews/2026-12-29-build-inventory-fifth_verification.md)). The sixth round closes those and writes the boundary down: the build trusts `setup.py` and `pyproject.toml` and nothing else. Nobody outside has read the sixth. The other three faults are still listed; their fixes follow in the next version. [The report](docs/reviews/2026-12-28-before-public_gpt-6.3-astra.md), word for word, and [what was done about each finding](docs/reviews/2026-12-28-before-public_verification.md).

**The lint fixes (version 0.1.3).** The other three code faults of that review were in lint. They were fixed in the lab repository on 2026-12-29 and 2026-12-30 and brought here. Two of the three were written by models of other vendors, to a brief, and checked by the coordinating session before they were committed: an OpenAI model wrote the check of every Status and Branch line, and a Google model read it (seven findings); a Google model wrote the read-first checks, and an OpenAI model read them (five findings). An OpenAI model then read the answers to both reports and made eleven more findings, five of them serious. Before that last report was answered, the boundary was written down: lint checks that a work order written in the plain form agrees with its header; it is not a Markdown renderer, it fails an order where it cannot tell what a reader would see, and it does not defend against an author who sets out to deceive it ([docs/CONTRACTS.md](docs/CONTRACTS.md) §1.3). Of the eleven, six were fixed, three are kept as they are (two now with a message that says why, one stated in the contract), one is listed as a limit, and the last was five gaps in the cases, each now covered. **That last answer has not been read by anyone outside.** Lint as it was before these fixes and lint with them give the same output over 658 real work orders in 24 checkouts of the lab's projects. The briefs, reports and answers are the `lint` files of 2026-12-29 and 2026-12-30 in [docs/reviews](docs/reviews).

Most of the earlier records are still in the lab repository, so they are the author's report and cannot be checked from here yet. The ones that can are in [docs/reviews](docs/reviews): the outside reviews of this repository's packaging, its README, its contract and guide, the content gate's gaps and the installed copy, word for word, with what was done about each finding.

## License

MIT; see [LICENSE](LICENSE).
