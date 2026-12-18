# How the harness is used

What working with the tool looks like, from a written task to merged code. The commands are listed in [COMMANDS.md](COMMANDS.md); what each file must look like is in [CONTRACTS.md](CONTRACTS.md). As of 2026-12-18.

This guide began as the lab's guide for the two people who first used the tool. That one's people, subscriptions and schedule are left out here, and each step says whether the tool does it or a person does. Steps marked *not built* are plans.

**In one line:** you talk to a coding agent; the harness underneath gives each task a written work order, a gate that runs the work and judges it, and a log of what happened and what it cost.

## 1. The pieces

People decide. The orchestrator, which is the agent session you are talking to, plans the work and starts workers. Workers, called lanes, make the changes, each in its own git worktree. The harness is the commands the orchestrator runs at each step, and the files those commands read and write.

```mermaid
flowchart TB
  subgraph people["People: decide"]
    p["approve spend, review,<br/>merge to main"]
  end
  subgraph orch["Orchestrator: plans and starts workers"]
    o["a coding agent session<br/>(Claude Code, Codex, ...)"]
  end
  subgraph harness["Harness: commands and files"]
    cmds["lint · gate · log · scoreboard<br/>registry · config · content · selftest"]
    hooks["a hook: checks files as they are written"]
    files["work orders, evidence logs,<br/>settings layers"]
  end
  subgraph lanes["Lanes: do the work, each in its own worktree"]
    w["a writer from one vendor"]
    r["a reviewer from another"]
  end
  people -- "talk, approve, review" --> orch
  orch -- "runs a command at each step" --> harness
  orch -- "starts each lane" --> lanes
  harness -- "judges what a lane produced" --> lanes
```

Three things people tend to assume, corrected:

- **It is not an agent.** You never talk to the harness. It decides nothing and starts no worker. The orchestrator calls a command; the harness answers with a verdict or a number.
- **It is not a running service.** Nothing runs between sessions: it is commands, one hook that fires as files are written, and files committed with the project.
- **It does not tie the steps together yet.** Nothing in the tool forces a review to exist, checks that the reviewer's vendor differs from the writer's, or binds a gate result to a commit. The person or the orchestrator makes the calls in order. A launcher that does this in one command is designed, *not built*.

## 2. One task, end to end

```mermaid
sequenceDiagram
  autonumber
  actor P as People
  participant O as Orchestrator
  participant H as Harness
  participant L as Lane
  participant C as CI
  P->>O: design the change together
  O->>H: harness lint (one work order per task)
  O->>P: this many workers, on this plan: go?
  P-->>O: yes
  O->>H: harness log start
  O->>L: start the lane in its own worktree
  L->>H: writes files (the hook checks them at once)
  O->>H: harness gate
  H-->>O: PASS, FAIL (retry) or ERROR
  O->>H: harness log attempt
  O->>L: review by a model from another vendor
  O->>H: harness log append (the review record)
  O->>C: open the pull request
  C->>H: run the gates and the selftest again
  P->>O: merge
  O->>H: harness log end, commit the log
```

| Step | Who | What happens |
|---|---|---|
| Design | People, orchestrator | You talk the change through. What is decided is written down in the project, so it outlives the conversation. |
| Work orders | Orchestrator, `harness lint` | One Markdown file per task: the files it may change, the files it must not, the gate that judges it, its review tier, and "done when" lines that each name a command. Lint rejects an incomplete order before any worker sees it. A misspelt header field is an error, so a typo cannot quietly drop a rule. |
| Approve | People | Nothing spends without a yes. The orchestrator says how many workers it will start and on which plan. A router and an estimator (`harness route`, `harness estimate`) are designed, *not built*: until they are, write the `task` record by hand with `harness log append` before the first attempt, or the scoreboard cannot group the task's attempts by model, effort and task type. |
| Build | Orchestrator, lane, the hook | Each lane gets its own worktree. In a project that turns the hook on, an output file is checked as it is written and the lane is told at once if it is invalid. |
| Gate | `harness gate` | The gate is run from outside the worktree, so a worker cannot edit its own judge. `harness log attempt` takes the gate's result as it is and writes the attempt's record. See §3. |
| Review | A model from another vendor; a person for P0 | A model does not count as an independent reviewer of work from its own vendor. Each review is checked against the files before anything acts on it, and the review goes in the log as a record. The tool checks the record's fields; it does not check that a review happened. |
| Merge | People, CI | CI runs the gates and the selftest on the pull request, so the result is the same whoever wrote the change. A person merges. |
| End | `harness log end` | The session is closed in the log, and the log is committed with the work. Over time the scoreboard shows which model does which kind of task well, and how often a gate could not judge. |

**What setting up projects taught**

- **Opt in first.** Write `.harness/project.json` before anything else. `harness lint` passes without it, but `harness log` refuses to write, so work done before the opt-in leaves no evidence.
- **Lint every batch with `--parallel` before starting it.** Plain `harness lint` only *warns* when two open orders own the same file; in one project 75 such warnings hid five batches that could not run. Check too that what each lane's gate needs is built by an earlier batch.
- **Name every value that identifies a person** in the work order: maintainer, author, contact, licence holder. A worker fills a blank from the neighbouring files ([CONTRACTS.md](CONTRACTS.md) §1.4).
- **The deliverable is a commit.** A gate judges the folder it is given; write gates to judge the commit at `HEAD` and to fail on uncommitted changes (§2.4 rule 6 of the contract).
- **In someone else's repository,** keep `.harness/` out of its status with `.git/info/exclude`, which every worktree shares, not with its `.gitignore`; and read its contributing rules before planning lanes in parallel.

## 3. The gate loop

A gate is a program. It runs the work, and its exit code is the verdict ([CONTRACTS.md](CONTRACTS.md) §2). ERROR exists so that a broken test setup is never blamed on the worker: it does not use up an attempt.

```mermaid
flowchart LR
  A["Lane attempt n<br/>in its own worktree"] --> G["harness gate<br/>outside the worktree,<br/>stdin closed, timeout"]
  G -- "exit 0" --> P["PASS<br/>the receipt names what passed,<br/>then review"]
  G -- "exit 1" --> F["FAIL<br/>retry with the gate's reason"]
  G -- "exit 3" --> E["ERROR<br/>could not judge: fix the gate,<br/>no attempt used"]
  F -- "attempt n+1" --> A
  F -.->|"same error 3 times, an A-B-A-B cycle, or the order's limit"| K["Kill: rewrite or reassign the order"]
```

- A PASS must say what it checked; `OK` alone is not a receipt. The result line is the last line the gate prints: `PASS|FAIL|ERROR <gate>: <text>`.
- A gate that wraps a tool translates the tool's own codes: pytest 2 to 4 and ruff 2 mean "could not judge", so they become ERROR; pytest 5 (no tests collected) is FAIL.
- Exit 2 is deliberately unused, so a gate's code is never confused with a hook's blocking code.
- A gate gets a short list of environment variables, not everything the orchestrator has, so a token in the orchestrator's environment does not reach a test script. What it prints is capped, with a note when it was cut.
- `harness log attempt` works out the kill rules from the earlier attempts in the same session's log and says when one is due. Logging a retry past a due rule is allowed only with `coached_instead_of_killed` set, which the scoreboard counts. Counting attempts across sessions is decided, *not built*.

**First-try rate** (how often a lane passes on its first attempt) counts one sample per task per model and effort: a rerun on the same model and effort is not a new sample, the same task on another model or effort is.

## 4. Where people decide

Most of a session is talking to the agent. These are the points where it stops and asks. They are the way of working the tool is built for; the tool does not enforce them.

- **Spend:** before workers start, and before every metered call.
- **Decisions:** the agent recommends; a design choice is made by a person.
- **P0 review:** a person reviews every change at the highest tier, whatever any model says.
- **Merges:** a person merges to `main`.
- **Usage readings:** no model can see a plan's usage meter, so a person reads the percentage and gives it, in the form the provider shows.

## 5. Settings, plans and pacing

Models, plans and lanes are data in one registry (`harnesslib/policy/registry.json`, [CONTRACTS.md](CONTRACTS.md) §6). Adding a model or a provider is a change to a file, not to code. The copy that ships turns no provider on. Each person turns on what they have in their own file, `~/.config/harness/registry.json`, which is never committed.

Every setting comes from three layers: the tool's, the project's (`.harness/<name>.json`, committed) and the person's (`~/.config/harness/<name>.json`). `harness config show` prints each value with the layer that set it.

- A personal file changes personal things: which providers are on, plan names, reset times, how the hook's results reach you. It cannot loosen a check. If it tries, it is not applied, and `harness config check` says why.
- A committed settings file that is a link is refused outright: a commit shows where a link points, not the settings that would run.
- `harness registry` shows which lanes can run on this machine and checks the files. `harness registry sync` writes the Claude Code lane files in `.claude/agents/` from the committed layers only, so they are the same whoever runs it.

**Pacing** is read by the scoreboard from the registry and the usage readings in the log:

- **The pace line** of a weekly or daily plan window is `100 × time since the reset ÷ the period + slack`. With a slack of 10, the line halfway through a week is at 60%. Over the line, the orchestrator offers a script or another plan before starting workers on that one.
- **A stop** (`stop_pct`) means no new workers on that window at or over it. A rolling window's reset moves, so it comes with the reading: `--usage session=40@16:06`. Readings can be logged mid-session with `harness log reading`.
- **A prepaid account** is paced on its balance: no new metered call at or below the person's reserve, and a reading older than a week counts as unknown.
- **An override** lifts a line or a stop for one window, on the person's word only (`harness log override`). It ends when that window resets, and the scoreboard keeps showing the line, marked as overridden.

Three rules keep the tool from calling something safe when it does not know:

- **The pool is never guessed from a model ID.** The same model can be reached through a subscription and through a paid API account. When one ID is on two providers, a reading must name its provider (`--usage openai:weekly=31`).
- **Every plan says what happens at its limit:** it stops, or it spills into a named prepaid balance. A plan that says neither fails the registry check.
- **An unverified model is not runnable.** A lane whose model the registry marks `unverified` is shown as not runnable, with the reason.

## 6. A second person, another machine

A work order carries everything a worker needs, so any agent that can run a command can run `harness lint`, `harness gate` and `harness log` as the order's "done when" lines, and CI runs the gate again on the pull request.

A person's registry file turns on only what they have. Nothing of anyone else's plans or spend reaches their sessions:

```json
{
  "providers": {
    "openai": {
      "enabled": true,
      "plan": "<your plan's name>",
      "at_limit": "stop",
      "pace": {"windows": {"weekly": {"reset": {"weekday": "<your reset day>", "time": "HH:MM", "zone": "America/Los_Angeles"}}}}
    }
  }
}
```

A second personal file, `~/.config/harness/project.json`, says how the hook's results reach you, for example on a machine with no macOS banners: `{"hooks": {"post-tool-use-validate": {"notify": ["file", "push"]}}}`. `harness config check` checks both files.

Each person also has an identity file, `~/.config/harness/identity.json`, naming the actor and the machine that the log's records carry.

## 7. Where it stands

The README's State section has the current numbers. Built: the validator and its rule sets, the gate runner, the hook, the evidence log and scoreboard, the registry, the settings layers, work-order lint, the content gate, and the selftest that holds each of them to its controls.

Designed, *not built*: the launcher (one command that starts a lane, runs its gate, records the review and binds the result to a commit); `harness route` and `harness estimate`; the checkpoint check; the release step. Not supported yet: Windows.

## Keeping this guide true

This guide restates the contract and the code; it decides nothing. When they disagree, the contract and the code win, and the guide is fixed.
