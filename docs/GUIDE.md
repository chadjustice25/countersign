# How the harness is used

What working with the tool looks like, from a written task to merged code. The commands are listed in [COMMANDS.md](COMMANDS.md); what each file must look like is in [CONTRACTS.md](CONTRACTS.md). As of 2026-12-23.

This guide began as the lab's guide for the two people who first used the tool. That one's people, subscriptions and schedule are left out here, and each step says whether the tool does it or a person does. Steps marked *not built* are plans.

**In one line:** you talk to a coding agent; the harness underneath gives each task a written work order, a gate that judges the work, and a log of what happened and what it cost.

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

## 2. A first run

Everything below works in an empty folder, with `harness` installed (or `bin/harness` of a clone, by its full path). It uses no model and spends nothing: you play the worker. Set up once per person and machine, who the log's records are by. An actor is letters, digits and hyphens.

```sh
mkdir -p ~/.config/harness
[ -e ~/.config/harness/identity.json ] || echo '{"actor": "Alex", "machine": "laptop"}' > ~/.config/harness/identity.json
```

A project, opted in, with a gate and one work order:

````sh
git init -q -b main hello && cd hello
mkdir -p .harness checks docs/tasks
echo '{"project": "hello"}' > .harness/project.json      # without this file, harness log refuses to write

cat > checks/greeting.sh <<'EOF'
#!/bin/sh
if [ "$(cat greeting.txt 2>/dev/null)" = "hello" ]; then
  echo "PASS greeting: greeting.txt holds the one word hello"; exit 0
fi
echo "FAIL greeting: greeting.txt must hold the one word hello" >&2; exit 1
EOF
chmod +x checks/greeting.sh

cat > docs/tasks/001-greeting.md <<'EOF'
# 001: a greeting

```harness-spec
{
  "spec_version": 1, "id": "001-greeting", "family": "code", "task_type": "text-file", "status": "open",
  "branch": "task/001-greeting", "owns": ["greeting.txt"], "review_tier": "P2",
  "gate": {"argv": ["checks/greeting.sh"], "timeout_s": 10}
}
```

## Goal
A file that greets.
## Read first
Nothing.
## You may change
- `greeting.txt`
## Build
1. Write `greeting.txt`, holding the one word hello.
## Known gaps
None.
## Done when
- `checks/greeting.sh` passes on the commit.
## Out of scope
Anything else.
## Result
(the worker fills this in)
## Review
(the reviewer fills this in)
EOF
harness lint                                             # PASS lint: 1 spec(s) ...
git add -A && git commit -qm "A gate and its work order"
````

The session, from the main checkout. A session ID starts with 8 lowercase hex characters; Claude Code sets one itself. `--usage` is a reading of a plan's meter, `provider/plan:window=percent`; `unknown` is allowed.

```sh
export HARNESS_SESSION_ID=$(python3 -c 'import uuid; print(uuid.uuid4())')
harness log start --orchestrator human --model none --goal "A first run" --usage example/free:weekly=unknown

cat > ../task.json <<'EOF'
{"record_type": "task", "task_id": "001-greeting", "spec": "docs/tasks/001-greeting.md", "family": "code",
 "task_type": "text-file", "review_tier": "P2", "estimate_id": null,
 "routing": {"provider": "example", "model_id": "none", "spawn_alias": null, "effort": null, "engine": "by-hand", "override": false}}
EOF
harness log append --record ../task.json

git worktree add -q -b task/001-greeting ../hello-001    # the lane: its own folder and branch
echo hallo > ../hello-001/greeting.txt                    # the worker's first attempt, with a mistake
git -C ../hello-001 add -A && git -C ../hello-001 commit -qm "A greeting"
harness gate docs/tasks/001-greeting.md --worktree ../hello-001 --json > ../gate.json || true    # FAIL
harness log attempt --gate-json ../gate.json --attempt 1 --engine by-hand --outcome retry

echo hello > ../hello-001/greeting.txt                    # the retry
git -C ../hello-001 commit -qam "Fix the greeting"
harness gate docs/tasks/001-greeting.md --worktree ../hello-001 --json > ../gate.json             # PASS
harness log attempt --gate-json ../gate.json --attempt 2 --engine by-hand --outcome pass

cat > ../review.json <<'EOF'
{"record_type": "review", "task_id": "001-greeting", "tier": "P2", "minutes": 1, "corrections": 0, "writer_provider": "example",
 "reviewer": {"person": "Alex", "agent": null, "model": null, "provider": null}}
EOF
harness log append --record ../review.json
git merge -q --no-ff -m "Merge task 001" task/001-greeting
harness log end --usage example/free:weekly=unknown --concurrent "none known" --deliverable greeting.txt
git add .harness && git commit -qm "Log of the first run"    # harness log writes the file; committing it is yours
harness scoreboard                                        # first-try rate 0/1: the first attempt failed
```

The session's log file now holds six records, one per line, in the order the commands wrote them:

```mermaid
flowchart TB
  r1["session_start<br/>harness log start"]
  r2["task<br/>harness log append"]
  r3["attempt 1: the gate says<br/>FAIL, outcome retry<br/>harness log attempt"]
  r4["attempt 2: the gate says<br/>PASS, outcome pass<br/>harness log attempt"]
  r5["review<br/>harness log append"]
  r6["session_end<br/>harness log end"]
  sb{{"harness scoreboard<br/>first-try rate 0/1: the<br/>first attempt failed"}}
  r1 --> r2 --> r3 --> r4 --> r5 --> r6 --> sb
```

**Where each command runs.** `harness lint`, `gate`, `log` and `scoreboard` run in the main checkout. `--worktree` tells the gate which folder to judge. Run from inside the lane, `harness gate` refuses an order that lies in the same folder, and `harness log` refuses to write in a linked worktree.

## 3. One task, end to end

```mermaid
sequenceDiagram
  autonumber
  actor P as People
  participant O as Orchestrator
  participant H as Harness
  participant L as Lane
  participant C as CI (the project's own)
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
  C->>H: run the gates again, if the project set that up
  P->>O: merge
  O->>H: harness log end, commit the log
```

| Step | Who | What happens |
|---|---|---|
| Design | People, orchestrator | You talk the change through. What is decided is written down in the project, so it outlives the conversation. |
| Work orders | Orchestrator, `harness lint` | One Markdown file per task: the files it may change, the files it must not, the gate that judges it, its review tier, and "done when" lines that each name a command. Lint reports an incomplete order before any worker sees it: a missing section or required field, an owned file the prose does not name, a misspelt field at the header's top level. It cannot tell a good "done when" command from a word in backticks, and does not look for misspelt keys inside `gate` or `budget` ([CONTRACTS.md](CONTRACTS.md) §1.3). |
| Approve | People | Nothing spends without a yes. The orchestrator says how many workers it will start and on which plan. A router and an estimator (`harness route`, `harness estimate`) are designed, *not built*: until they are, write the `task` record by hand with `harness log append` before the first attempt, or the scoreboard cannot group the task's attempts by model, effort and task type. |
| Build | Orchestrator, lane, the hook | Each lane gets its own worktree. In a project that turns the hook on and says which files it covers (§6), such a file is checked as it is written and the lane is told at once if it is invalid. |
| Gate | `harness gate` | The gate is run from outside the worktree, so a worker cannot edit its own judge. `harness log attempt` takes the gate's JSON and writes the attempt's record: the verdict, the reason, the time and a signature of the error. See §4. |
| Review | A model from another vendor; a person for P0 | A model does not count as an independent reviewer of work from its own vendor. Each review is checked against the files before anything acts on it, and the review goes in the log as a record. The tool checks the record's fields; it does not check that a review happened. |
| Merge | People, CI | Run the gates again in the project's CI, so the result does not depend on whose machine it was: the project sets that up, and this repository ships no workflow for it (its own CI runs its selftest, an install check and a secret scan, on push). A person merges. |
| End | `harness log end` | The session is closed in the log. Then commit `.harness/log/`: the command does not. After the merge is a good time, since the review and the merge are part of the record. Over time the scoreboard shows which model does which kind of task well, and how often a gate could not judge. |

**What setting up projects taught**

- **Opt in first.** Write `.harness/project.json` before anything else. `harness lint` passes without it, but `harness log` refuses to write, so work done before the opt-in leaves no evidence.
- **Lint every batch with `--parallel` before starting it.** Plain `harness lint` only *warns* when two open orders own the same file; in one project 75 such warnings hid five batches that could not run. Check too that what each lane's gate needs is built by an earlier batch.
- **Name every value that identifies a person** in the work order: maintainer, author, contact, licence holder. A worker fills a blank from the neighbouring files ([CONTRACTS.md](CONTRACTS.md) §1.4).
- **The deliverable is a commit.** A gate judges the folder it is given; write gates to judge the commit at `HEAD` and to fail on uncommitted changes other than the lane's own `.harness/` files (§2.4 rule 6 of the contract).
- **In someone else's repository,** where nothing of the harness is to be committed, keep `.harness/` out of its status with `.git/info/exclude`, which every worktree shares, not with its `.gitignore`. This hides new logs and settings from git, so do not do it in a project whose logs you mean to commit. And read its contributing rules before planning lanes in parallel.

## 4. The gate loop

The work order and the gate program sit outside the lane's worktree, and the runner refuses them when they do not, so a worker cannot edit its own judge:

```mermaid
flowchart TB
  subgraph main["The main checkout"]
    order["Work order<br/>names the gate"]
    prog["Gate program"]
  end
  runner{{"harness gate"}}
  subgraph wt["The worker's worktree"]
    work["The work to be judged"]
  end
  bad["A work order or a gate<br/>program that sits<br/>inside the worktree"]
  verdict["PASS, exit 0<br/>FAIL, exit 1: the reason<br/>goes to the retry<br/>ERROR, exit 3:<br/>could not judge"]
  order --> runner
  prog --> runner
  runner -- "runs the program there:<br/>no input, a timeout" --> wt
  runner --> verdict
  bad -. "refused: ERROR" .-> runner
```

The tool does not follow what the gate program then reads: keep the gate, and what it loads, out of the worker's reach.

A gate is a program. It runs the work, and its exit code is the verdict ([CONTRACTS.md](CONTRACTS.md) §2). ERROR exists so that a broken test setup is never blamed on the worker: it should not use up an attempt (the caller numbers the attempts, so this is the orchestrator's to keep).

```mermaid
flowchart LR
  A["Lane attempt n<br/>in its own worktree"] --> G["harness gate<br/>outside the worktree,<br/>stdin closed, timeout"]
  G -- "exit 0" --> P["PASS<br/>the receipt names what passed,<br/>then review"]
  G -- "exit 1" --> F["FAIL<br/>retry with the gate's reason"]
  G -- "exit 3" --> E["ERROR<br/>could not judge: fix the gate,<br/>no attempt used"]
  F -- "attempt n+1" --> A
  F -.->|"same error 3 times, a repeating cycle, or the order's limit"| K["Kill: rewrite or reassign the order"]
```

- A PASS should say what it checked; `OK` alone is not a receipt, and the runner does not refuse it. The result line is the last line the gate prints: `PASS|FAIL|ERROR <gate>: <text>`.
- A gate that wraps a tool translates the tool's own codes: pytest 2 to 4 and ruff 2 mean "could not judge", so they become ERROR; pytest 5 (no tests collected) is FAIL.
- Exit 2 is deliberately unused as a verdict, so a gate's code is never confused with a hook's blocking code.
- A gate gets a short list of environment variables, not everything the orchestrator has, so a token in the orchestrator's environment does not reach a test script unless the project's `gate` settings or the work order name it. Commit those settings: the runner reads them as they are on disk. What it prints is capped, with a note when it was cut.
- `harness log attempt` works out the kill rules from the earlier attempts in the same session's log: the same error 3 times, a cycle of two or three errors, or attempt 8. It refuses a retry when one is due, unless `--coached` says you kept going past it, which the scoreboard counts. The order's own `max_attempts` is not read: keeping to it is the orchestrator's part. Counting attempts across sessions is decided, *not built*.

**First-try rate** (how often a lane passes on its first attempt) counts one sample per task per model and effort: a rerun on the same model and effort is not a new sample, the same task on another model or effort is.

## 5. Where people decide

Most of a session is talking to the agent. These are the points where it stops and asks. They are the way of working the tool is built for; the tool does not enforce them.

- **Spend:** before workers start, and before every metered call.
- **Decisions:** the agent recommends; a design choice is made by a person.
- **P0 review:** a person reviews every change at the highest tier, whatever any model says.
- **Merges:** a person merges to `main`.
- **Usage readings:** no model can see a plan's usage meter, so a person reads the percentage and gives it, in the form the provider shows.
- **A look:** when the result is something only an eye can judge, a person marks it on a review page, and their verdict comes before the merge (§9).

## 6. Settings, plans and pacing

Models, plans and lanes are data in one registry (`harnesslib/policy/registry.json`, [CONTRACTS.md](CONTRACTS.md) §6). Adding a model or a provider is a change to a file, not to code. The copy that ships turns no provider on. Each person turns on what they have in their own file, `~/.config/harness/registry.json`, which is never committed.

Every setting comes from three layers: the tool's, the project's (`.harness/<name>.json`, committed) and the person's (`~/.config/harness/<name>.json`). `harness config show` prints each value with the layer that set it.

- A personal file changes personal things: which providers are on, plan names, reset times, how the hook's results reach you. It cannot loosen a check. If it tries, it is not applied, and `harness config check` says why.
- A committed settings file that is a link is refused outright: a commit shows where a link points, not the settings that would run.
- `harness registry` shows which lanes this machine's settings allow and checks the settings. `harness registry sync` writes the Claude Code lane files in `.claude/agents/` from the committed layers only, so they are the same whoever runs it.

```mermaid
flowchart TB
  tool["First, the tool's layer<br/>harnesslib/policy/lint.json<br/>ships with the tool"]
  project["Then the project's layer<br/>.harness/lint.json<br/>committed"]
  person["Last, the person's layer<br/>~/.config/harness/lint.json<br/>never committed"]
  rule{"Does the person's<br/>layer loosen<br/>a check?"}
  dropped["It is not applied:<br/>the committed layers<br/>are used, and harness<br/>config check says why"]
  effect(["The values in effect.<br/>harness config show<br/>prints each with the<br/>layer it came from"])
  tool -- "a later layer wins,<br/>key by key" --> project --> person --> rule
  rule -- "no" --> effect
  rule -- "yes" --> dropped --> effect
```

Shown for `lint.json`. The other four settings files are layered the same way; what a person's layer may not change differs by file ([CONTRACTS.md](CONTRACTS.md) §7).

**Turning the hook on** takes two files, both committed with the project. `.harness/project.json` says what it checks: here, JSON files under `findings/`, against the research rules.

```json
{
  "project": "hello",
  "hooks": {"post-tool-use-validate": {"mode": "enforce", "outputs": [{"glob": "findings/*.json", "rules": "research-lane"}]}}
}
```

`.claude/settings.json` has Claude Code call it (`harness` must be on the PATH; from a clone, give its full path):

```json
{
  "hooks": {"PostToolUse": [{"matcher": "Write|Edit", "hooks": [{"type": "command", "command": "harness hook post-tool-use-validate"}]}]}
}
```

**Pacing** is read by the scoreboard from the registry and the usage readings in the log:

- **The pace line** of a weekly or daily plan window is `100 × time since the reset ÷ the period + slack`. With a slack of 10, the line halfway through a week is at 60%. Over the line, the orchestrator offers a script or another plan before starting workers on that one.
- **A stop** (`stop_pct`) means no new workers on that window at or over it. A rolling window's reset moves, so it comes with the reading: `--usage session=40@16:06`. Readings can be logged mid-session with `harness log reading`.
- **A prepaid account** is paced on its balance: no new metered call at or below the person's reserve. A reading older than `max_age_days` (a week unless set) counts as unknown.
- **An override** lifts a line or a stop for one window, on the person's word only (`harness log override`). It ends when that window resets, or earlier with `--until`, and the scoreboard keeps showing the line, marked as overridden.

Three rules keep the tool from calling something safe when it does not know:

- **The pool is not guessed from a model ID that two providers hold.** The same model can be reached through a subscription and through a paid API account. When one ID is on two providers, a reading must name its provider (`--usage openai:weekly=31`), and `harness log attempt` asks a metered attempt for its own.
- **Every plan says what happens at its limit:** it stops, or it spills into a named prepaid balance. A plan that says neither fails the registry check.
- **An unverified model is not runnable.** A lane whose model the registry marks `unverified` is shown as not runnable, with the reason.

## 7. A second person, another machine

A work order carries everything a worker needs, so the worker can be any agent that can edit files and commit. It can run the gate's own program in its worktree to see where it stands; the verdict that counts is the orchestrator's `harness gate`, from the main checkout.

A person's registry file turns on only what they have, and is never committed:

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

**What the others can see.** The logs are committed, so everyone with the repository can read everyone's plan names, usage readings, balances and spend. The scoreboard keeps them apart: where more than one person has written logs, each gets their own lines, and one person's reading or override never stands for another's. It cannot tell whether two people share an account, so spending on a provider counts against each person's balance there.

## 8. Where it stands

The README's State section has the current numbers. Built: the validator and its rule sets, the gate runner, the hook, the evidence log and scoreboard, the registry, the settings layers, work-order lint, the content gate, and the selftest that holds each of them to its controls.

Designed, *not built*: the launcher (one command that starts a lane, runs its gate, records the review and binds the result to a commit); `harness route` and `harness estimate`; the checkpoint check; the release step. Not supported yet: Windows.

## 9. Work a person judges by eye

Added 2026-12-28 from use in the lab, on a project that draws a map. This section names a practice. The tool has no command or record for it, and the lab's field report that the figures below come from is not published here.

A gate cannot judge a look. When the result is a map, a screen, art, a render, a chart or a layout, or when a person has to mark many items, the lead agent puts the real output on a private interactive page instead of asking in chat. The person clicks and marks, each mark is saved as it is made, and the lead reads the marks back as data. A question in chat gets a sentence back; one such page got 156 roads and 22 regions marked before a work order existed, and the project's automatic check was then calibrated on those marks.

**Three pages, by when they come:**

| Page | When | What it shows | What comes back |
|---|---|---|---|
| Choices | Before any work order, while the shape of the work is unknown | Sketches or a working prototype of the options, drawn over the real output, with questions | Answers, pins on exact spots, and often a design in the person's own words that is none of the options |
| Survey | Before the fix is planned | The real output, every item selectable | A mark per item, right or wrong and where; the marks calibrate the automatic check and set the work order's scope |
| Verdict | After the gate passes, before the merge | Before and after | "Merge it" or "Fix first", per group and overall |

The survey and the verdict, as one loop:

```mermaid
flowchart TB
  out["The real output<br/>a map, a screen,<br/>a chart, a layout"]
  page["A private page where<br/>every item can be marked"]
  marks["The person's marks,<br/>saved as they are made<br/>and read back as data"]
  order["The work order's scope,<br/>and the automatic check,<br/>set from the marks"]
  fix["The fix, through its gate"]
  verdict(["Before and after,<br/>side by side: Merge it,<br/>or Fix first"])
  out --> page --> marks --> order --> fix --> verdict
  verdict -- "Fix first" --> order
```

**What every page must have:**

- **The real output.** Draw what the product draws, from its own code or screenshots of it. A stand-in invites marks on faults the product does not have.
- **A mark per item, in the person's terms.** List faults by where they sit. Always offer "this one is right", since right marks calibrate a check as much as wrong ones. Every mark takes a free note.
- **A place to mark what is missing**, and a verdict per group so the person need not mark every item.
- **Every input saved as it is typed.** A mark must never depend on a Save button.
- **A store the lead reads.** The marks come back as data and are copied into the project, so they outlive the page and nothing is retyped.
- **A drawer for the person's own reference pictures.** They stay in the person's browser and are never published with the page, because they are often photographs of copyrighted work.
- **An honest status line:** saved to the page's store, or saved in this browser only. A page that can fall back to the browser also needs a button that copies the marks out, so the person can hand them to the lead.
- **The current state.** When a fix changes what a page shows, redraw it and say at the top which state it shows, or the person marks faults that are already cured.

**Test before handing a page over:**

1. An old mark loads, a new mark saves, and a reload keeps it.
2. A narrow screen fits, and the console is clean.
3. **Every control changes the output somewhere.** On one choices page an option made the sketch ignore two others. Nothing threw, the checks in 1 and 2 had all passed, and the person stopped marking.
4. Drags work with a real pointer and a real finger, if the page has any.
5. One part of the page matches a screenshot of the real thing.

Then say what was tested and what has not been seen in the person's own browser.

**Reading the marks:**

- Read them when the person says they have marked, not on a timer.
- Report counts by kind first, then the notes word for word, then what they mean.
- Where the automatic check and the marks disagree, read the disagreements; do not bend the rule to fit. They usually name the next piece of work.

**When not to build one:** a yes-or-no question, a handful of items that fit in a chat table, or anything a check judges as well as the person can.

**What the tool does not do here:** the log has no record for a person's marks or their verdict, there is no kit for building a page, and no gate waits for the verdict. Until that changes:

- Copy the marks into the project as a file.
- Marks from a choices or survey page exist before the work order does, so name their file in the notes of the task record when it is written.
- A verdict comes after the gate, and the log only appends. Name its file in the notes of the review record.
- Decide per project whether the marks file is committed. It holds the person's own words, and a committed file, like the committed log, can be read by everyone with the repository.

## Keeping this guide true

This guide restates the contract and the code; it decides nothing. When they disagree, the contract and the code win, and the guide is fixed.
