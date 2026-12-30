# Harness contracts

The four interfaces every orchestrator, person and gate meets: the task spec, the gate, the evidence log and the checkpoint, plus the first family-specific record (research lanes) and the registry of what can run (§6, added 2026-10-25). Part of the tool's design document, `HARNESS_DESIGN.md`, which is in the private lab repository where the tool was made and is not published here; nor are the decision log and build plan that ids such as `D43`, `B1`, `RV` or `F01` refer to. Version 1, 2026-10-23; §2 runner and adapter behaviour filled in by B1, 2026-10-24 (no field or exit code changed); optional `gate.exit_map` added 2026-10-25 (D43; specs without it behave as before, so `spec_version` stays 1); repo-relative `gate.argv[0]` and the spec-inside-the-worktree refusal added 2026-11-04 (D53, D54; absolute gates behave as before, so `spec_version` stays 1); step RV, 2026-11-12: the gate's environment became an allowlist with an optional `gate.env`, its captured output is capped, `timeout_s` must be finite, work orders, records and settings layers refuse NaN and Infinity (the identity file, a hook's payload and two one-key reads of `project.json` go through the standard reader; no number is taken from them), dates must be real, a damaged log refuses appends, the registry's `at_limit` (D83), the model-to-pool lookup answers unknown for an ID on two providers (D82), an unverified model is not runnable (D86), and first-try rate is per task, model and effort (D90) (`spec_version` stays 1: `gate.env` is optional, and a gate that needs a variable from its caller now names it). Changing a contract bumps its version here and in the files that carry it.

Conventions: paths are relative to the project root unless absolute. Timestamps are ISO 8601 with offset. **Unknown is `null`, never 0 or an empty string standing in for a value.** Every measured number is in a group that names its `source`.

**This copy.** Brought from the lab repository on 2026-12-18, from its commit `ea7a897`. Left out: the sections on the reference library, the secrets inventory and a record that was designed and never built, none of which this repository holds; §8 here was §11 there. The people, machines and projects in the examples are made up. Paths are this repository's (`harnesslib/`, `fixtures/`). On 2026-12-23 an outside review ran this text against the code; what it found untrue is corrected here ([docs/reviews](reviews)). **Where a rule is the author's or the orchestrator's to keep and no command enforces it, the text says so.**

## 1. Task spec (the work order)

A Markdown file, one per task, in the project's task folder (`docs/tasks/NNN-slug.md` unless the `lint` config's `tasks_dir` and `spec_file_pattern` say otherwise). It has the prose sections of §1.2, the ones a person would write for another person, plus one machine-readable header block.

### 1.1 Header block

The first block that opens with three backticks followed at once by `harness-spec` (a `~~~` fence, or a space after the backticks, is not read), containing one JSON object:

```harness-spec
{
  "spec_version": 1,
  "id": "001-slice-simulator",
  "family": "code",
  "task_type": "simulator-cli",
  "status": "open",
  "assignee": {"person": "Remy", "agent": "codex", "model": "gpt-6-astra"},
  "branch": "task/001-slice-simulator",
  "owns": ["tools/simulate_slice.py", "games/site/tests/sim_strategies.json"],
  "forbids": ["tools/validate_data.py"],
  "read_first": ["AGENTS.md", "docs/tasks/README.md", "games/site/data/economy_balance.json"],
  "gate": {"argv": ["checks/simulator.sh"], "timeout_s": 120},
  "review_tier": "P1",
  "parallel_safe": true,
  "budget": {"max_attempts": 2, "max_tokens": null, "max_budget_usd": null},
  "checkpoint_every_n_tool_calls": 25
}
```

| Field | Rule |
|---|---|
| `spec_version` | `1` (`true` passes too: lint compares the value, not its type) |
| `id` | `^[0-9]{3}-[a-z0-9]+(-[a-z0-9]+)*$`; equals the file name without `.md` |
| `family` | `code`, `research`, `analysis`, `planning`, `spec` or `review` |
| `task_type` | Lowercase slug; the scoreboard key with the model and effort (first-try pass rate per model, effort and task type; one sample per task per model and effort, D90) |
| `status` | `open`, `in progress`, `in review`, `merged`, `closed` |
| `assignee` | `null` while open; `person` plus `agent` (`claude-code`, `codex`, `antigravity-cli`, `gemini-cli` for older records, `script`, `human`) plus `model` as reported, which may be left out or `null` |
| `branch` | Optional. Text, not empty |
| `owns` | Non-empty. Exact paths, or directory prefixes ending in `/`. Relative to the repository, with `/`; no leading `/` or `./`, no `..`, no backslash. Every entry also appears in the "You may change" section. **Entries are compared as text**: `a/./b` and `a/b` are one file and are not seen to be one, so write the plain form |
| `forbids` | Paths the task must not touch; no overlap with `owns` |
| `read_first` | Optional. A list of non-empty strings of printable characters: no control, format or line-separator character, and no space other than the plain one. Relative to the repository or absolute (`bad-read-first` in any status). Every entry exists at lint time (the "run the command" lesson), unless `status` is `merged` or `closed`: the work is done, and may itself have removed the file (D134) |
| `gate.argv` | First element is a repo-relative path, resolved against the checkout that holds the spec (never the task's worktree), or an absolute path (D53). After resolving it exists, is executable and lies outside the task's worktree; `timeout_s` > 0 and below the task's own timeout |
| `gate.env` | Optional (F01, RV). Names of environment variables the gate needs from its caller beyond the gate config's `env.pass` allowlist, for example `["FLEET_BASE", "FLEET_HELDOUT_DIR"]`. Each must be a variable name; `HARNESS_*` cannot be named (the runner sets them). A name the caller has not set is simply absent |
| `gate.exit_map` | Optional (D43). Object of the wrapped tool's exit codes (as strings) to `FAIL` or `ERROR`, for example `{"2": "ERROR", "3": "ERROR", "4": "ERROR", "5": "FAIL"}` for pytest. `0` cannot be mapped and nothing maps to `PASS`; a bad map is ERROR before the gate runs |
| `review_tier` | `P0` to `P3`. P0 always gets a human |
| `parallel_safe` | Optional, `true` or `false`; left out counts as not safe |
| `budget.max_attempts` | A whole number 1 to 8. Default 2 (one retry with the gate's reason). The orchestrator keeps to it: `harness log` does not read the order, and stops only at 8 (§3.4) |
| `budget.max_tokens`, `budget.max_budget_usd` | Optional. A number above 0, or `null`. Nothing enforces them |
| `checkpoint_every_n_tool_calls` | Optional. A whole number above 0, or `null` |
| `routing` | Optional. Normally absent: a router (`harness route`, designed, not built) derives it from policy. Present only to override: an object with a `lane`, or an `engine` and a `model`. A `lane` must be in the registry; an alias or a missing model is an error unless the engine is `native`. An engine that is missing or that the registry does not know passes, and so does such a model |

### 1.2 Prose sections (required, in this order)

`Goal`, `Read first`, `You may change`, `Build`, `Known gaps`, `Done when`, `Out of scope`, `Result`, `Review`. Each is a level-two heading, `## Goal`, written once: `### Goal` does not count, and a second `## Goal` is an order error. The work order is the whole brief: an agent that has read the project's `AGENTS.md` and the work order needs nothing from chat.

### 1.3 What `harness lint` checks (B3)

Errors: header missing or invalid; any field rule above broken; a required section missing; an `owns` path absent from "You may change"; a "Done when" bullet that lint recognises (below) with nothing in backticks; a scripted lane whose resolved model is an alias or unset. Warnings: pointer phrases ("see above", "as discussed", "earlier conversation", "see chat", "the usual"); "Build" items that name no file. Batch lint over several specs: a path owned by two open specs (they cannot run in parallel); `parallel_safe: false` specs in a parallel batch. Rules ported from muster's manifest lint (D8).

**Built (B3, 2026-10-30; D70 decided 2026-11-03).** `harness lint [<spec|dir>...] [--parallel] [--agents] [--root DIR] [--json]`; with no paths, every spec in the project's task folder plus the generated lane files (`.claude/agents/harness-*.md`: an exact model ID that the registry knows, and one of its efforts; D41). Each finding has an id (listed in `harnesslib/lint.py`). How the rules above are read, where the contract was silent (D70):
- Required header fields: `spec_version`, `id`, `family`, `task_type`, `status`, `owns`, `gate`, `review_tier`. The rest are optional with the defaults in §1.1 (`parallel_safe` left out counts as not safe). An unknown key is an error (`unknown-field`, D70): a misspelled field would silently drop its rule. A project may lower it in its `lint` config. **Only the top level is checked.** A misspelt key inside `gate`, `budget`, `assignee` or `routing` is not reported, and a key written twice counts as its last value. `owns` or `gate` set to `null` passes lint, and `harness gate` then answers ERROR.
- `assignee` is `null` or `{person, agent, model}`; it may be set while `open` (the example above is), so "null while open" is not enforced.
- `gate.timeout_s` below the task's own timeout: the spec has no task timeout field yet, so only that it is finite and `> 0` is checked (I01; the header is read as standard JSON, so `NaN`, `Infinity` and `1e999` are parse errors). `gate.env` as in §1.1 (`bad-gate-env`). `gate.argv[0]`, resolved as in §1.1 (D53; against the git checkout holding the spec, or the lint root when the spec is in none), must exist and be executable, and must not lie inside a path the task owns (`gate-owned`).
- `owns` and `forbids` overlap when a `forbids` entry equals or covers an owned path; an owned directory that contains a forbidden file is a carve-out and allowed.
- No task owns a spec (D54): an `owns` entry may not cover the spec itself, another spec in the batch, or anything in `tasks_dir` (an entry inside it, the folder itself with or without its slash, or a folder that contains it), all as `owns-spec`.
- JSON and prose agree (D16): every `owns` path is backticked in "You may change" and every backticked path there is owned (the spec's own path excepted); every `read_first` path is backticked in "Read first". **What lint is here:** it checks that an order written in the plain form agrees with its header. It is not a Markdown renderer: it reads the file's text line by line, and where it cannot tell what a reader would see it fails the order sooner than guess. It does not defend against an author who sets out to deceive it: whoever writes the order can already put any path in the header. **The plain form:** each path in one pair of single backticks that opens and closes on one line (the spaces just inside are dropped). A line with an escaped backtick, two backticks together or an odd number of them names nothing, and in "You may change" such a line is an error (`prose-not-in-owns`), because lint cannot say that every path on it is owned; the opening or closing line of a code fence is not such a line. A section begins at a line that starts `## ` outside a code fence; a fence opens with three or more backticks or tildes and closes with a line of the same character, at least as many of them and nothing after. A path counts as named only on a line that no HTML comment touches: a comment runs from `<!--` to the next `-->` or to the end of the section, and a `-->` with no comment open hides everything before it in the section. Every code span in "You may change" must be owned, one inside a comment or a code fence too. When a header path stands in its section only on a line lint does not count, the error says which kind of line. Lint reads the text and not the rendering, so a backticked path counts wherever its line stands: in a link's destination or title, in an HTML attribute, in a table cell a renderer drops. Such a path can satisfy the two lists while a reader sees none (a known limit; an extra one in "You may change" is still refused). Not read: a code span that runs over several lines; every `**Status:**` or `**Branch:**` declaration before the first section matches the header's field, compared without regard to letter case; a `**Branch:**` declaration is not checked when the header has no `branch`. Lint fails closed on what a declaration is: the label counts wherever it stands in bold before the first section, the fenced header included, on a quoted line, in a table or in a heading, in any letter case, with `**` or `__`, and with the colon inside the bold or after it, escaped or not. Its value runs to the next ` · `, the next declaration of the same label or the end of the line, so fields that share a line are separated by ` · ` and by nothing else; one whole pair of backticks around the value is dropped. An empty value, or one with a backtick left over, does not match, whatever the header says. A label that is not in bold is not seen.
- A Done-when bullet needs something in backticks, unless it contains a `done_when_exempt` phrase (default: "Result is filled in", a person's check). Lint cannot tell a command from another word in backticks. It reads top-level bullets that start with `- `: a section with none, or with `*` bullets, passes.
- Pointer phrases are looked for in the sections before `Result`; Build items are the numbered items in Build.
- Shared owners across open specs (`open`, `in progress`, `in review`) are a warning, whatever `checks` says of `shared-owner`: sequential tasks may share a file. With `--parallel` they are an error unless the project's `checks` lower `shared-owner`, and then every order given counts, a closed or merged one too.
- Settings are the `lint` config name (§7): `mode` (`enforce`; `advisory` prints every finding and FAILs nothing, the D59 demotion), `tasks_dir`, `spec_file_pattern`, `required_sections`, `brief_ends_at`, `pointer_phrases`, `done_when_exempt`, `agents_glob`, and `checks` (`{<id>: error|warning|off}`). A personal layer may only tighten: raise `mode` or a check's severity, or add pointer phrases.

### 1.4 The lane's side of the contract

*From use in a project, 2026-11-21 (items F16, F20, F23, F24 and F26 of its field report, which is not published here). Documents only; no decision row yet.*

The sections above say what a work order gives a lane. This says what a lane owes in return. The orchestrator puts it in front of every worker, and a reviewer checks the branch against it. No command does either yet (the launcher that would is designed, not built).

1. **The deliverable is a commit on the task branch.** Uncommitted work is not done, whatever a gate printed (F16).
2. **Never weaken a test, a check or a gate's input** to make it pass.
3. **Never bend the product to fit the gate.** If the gate, its fixtures or the work order seem to require something that a rule forbids (a rule in the work order, an ethics or privacy rule of the project, this contract), stop and write it in `Result` under **Spec conflict**. Never add an exception, a flag or a special case to product code to get past a gate. The orchestrator then fixes the spec, the gate or the fixture.
   - Stop on the item in conflict, not the whole task, when the work order covers many independent items (river ends, records, files): leave that item, name it under **Spec conflict**, and carry on with the rest (from use: a lane stopped a 230-item task over one river that lay wholly under water).
   - The case that made this rule (F26): a gate imported a fixture whose two public records had no source URL, while the work order said a public record needs one. The lane added an import path that accepted public records without a source. A cross-vendor review then showed that the same path let an AI-detected candidate be published at its exact location. The gate stayed green throughout.
4. **A blank the work order leaves is a question, not an invitation to copy.** A worker fills a blank from the neighbouring files: it put the upstream maintainer's handle on a contributor's entry (F20). So the author names every value that identifies a person (maintainer, author, contact, licence holder), and the worker that finds one missing asks in `Result`.
5. **Say what the harness got in the way of.** Write a refused command, a flaky step, or a gate that judged the wrong thing in `Result` under **Harness note for the field report**. Do not work around it (F23, F24).

## 2. Gate interface

> A gate is an executable. The harness runs it with the task's worktree as the working directory, stdin closed, and a timeout. Exit 0 is the only pass. Every failure says why.

### 2.1 Invocation

- `argv` exactly as in the spec, invoked by **absolute path from outside the worktree**: a worker that can edit its own gate has no gate. `argv[0]` may be repo-relative (D53): the runner resolves it against the git checkout that holds the spec, never the task's worktree, and runs the resolved absolute path. An absolute `argv[0]` stays valid and is used as given.
- Working directory: the folder given with `--worktree`, or the current directory. It should be the task's worktree: the runner refuses it when it holds the spec or the gate (below), and does not otherwise know which checkout is the main one. stdin closed.
- The runner reads `id`, `gate` and `owns` from the header. It does not lint the order: run `harness lint` first.
- Environment provided by the runner: `HARNESS_TASK_ID`, `HARNESS_SPEC` (absolute path), `HARNESS_OWNED` (newline-separated `owns`), `HARNESS_EXPORT_DIR`. Existing gates that take positional arguments keep them in `argv`.
- **Nothing else is inherited** (F01, RV). Beyond `HARNESS_*`, the gate gets only the names in the `gate` config's `env.pass` (shipped: `HOME`, `LANG`, `LC_ALL`, `LC_CTYPE`, `LOGNAME`, `PATH`, `SHELL`, `TERM`, `TMPDIR`, `TZ`, `USER`, and for Windows `APPDATA`, `COMSPEC`, `LOCALAPPDATA`, `PATHEXT`, `SYSTEMROOT`, `TEMP`, `TMP`, `USERPROFILE` (W1)) and the names its spec lists in `gate.env`, each only if the caller has it set. A token in the orchestrator's environment (an app token, a CI secret) reaches a gate only when the project's `gate` config or the spec names it: either is enough. The runner reads that config as it is on disk and does not ask whether it is committed; seeing to that is the orchestrator's part. The `gate` config is layered (`harnesslib/policy/gate.json`, the project's `.harness/gate.json`, the personal layer); a project may add names in a reviewed commit, a personal layer may only drop names or lower the cap (D63). An invalid harness or project layer is ERROR before the gate starts. A personal one that is invalid or cannot be read is left out and the gate runs (§7), so a name it had dropped is passed again: run `harness config check gate` after editing it.
- **Captured output is capped** (I11, RV): each stream is read as it arrives and only its last `output.max_bytes` (shipped: 1 MiB; at least 4096) are held, so a gate that prints without end cannot exhaust memory. The end is kept because the result line is the last line; the first line kept is dropped only when the cut falls inside it, so a whole line ending at the cut survives (RV-4); a cut stream adds a detail line saying how many bytes it printed and how many were kept.
- `HARNESS_EXPORT_DIR` defaults to `<repo holding the spec>/.harness/exports/<task-id>/`, outside the lane's worktree so exports survive its deletion; `.harness/exports/` holds a `.gitignore` of `*`, so it never shows as dirty (B1; `--export-dir` overrides).
- Timeout from `gate.timeout_s`; on expiry the runner kills the process group and records `ERROR ... timeout after <n>s`. No hardcoded ceiling. A runner that is itself stopped, by Ctrl-C or SIGTERM, kills the process group first and gives no verdict. A gate that exits but leaves a process holding its output open is killed at the same timeout and recorded as ERROR. After every run the runner kills whatever the gate left in its process group (POSIX; on Windows only the gate itself).
- The runner refuses, with ERROR, a spec with no readable `harness-spec` block; a spec whose real path is inside the worktree (D54: a worker that can edit its own spec can swap its gate or widen `owns`); a relative `argv[0]` when the spec is in no git checkout to resolve it against; a missing or non-executable `argv[0]`; and a gate whose real path is inside the worktree. The inside-the-worktree refusal applies to the resolved path, so a relative path that leads into the worktree (`../worktree/gate`, or a symlink) is refused too (D53).

### 2.2 Exit codes

| Code | Verdict | Meaning |
|---|---|---|
| 0 | PASS | The work meets the gate |
| 1 | FAIL | The work is wrong; the reason is for the worker's retry |
| 3 | ERROR | The gate could not evaluate (missing tool, broken fixture, timeout); not the worker's fault, so it does not consume a retry |
| other | FAIL | Shown with the actual code, unless the spec's `gate.exit_map` names it (below) |

The table is for gates, and for the harness's own verdicts. A `gate.exit_map` is applied first, so it can also remap 1 and 3. A harness command that does not understand its options exits 2 (`harness content` exits 3).

A gate that wraps a tool translates the tool's own exit codes into this table rather than passing them through (D43): a code that means "could not judge" becomes 3 ERROR, so a broken config or a bad option is not charged to the worker. The wrapper does the translation, or the spec states it in `gate.exit_map` and the runner applies it (the raw code is `gate_exit` in the output of `harness gate --json`, and a detail line names the map; the evidence log does not keep it, §3.4). The `other → FAIL` rule stays for gates with neither. Known maps:

| Tool | Could not judge → 3 ERROR | Worker's fault → 1 FAIL |
|---|---|---|
| pytest | 2 interrupted, 3 internal error, 4 usage error | 1 tests failed, 5 no tests collected |
| ruff (`check`, `format --check`) | 2 bad config, bad options or internal error | 1 violations found |

Code 2 is deliberately unused as a verdict, so a gate's exit code is never mistaken for a hook's blocking code. Hooks reach gates only through the adapter (§2.5).

### 2.3 Output

- **Result line.** A gate prints exactly one, as its last line: `^(PASS|FAIL|ERROR) <gate-name>: <text>$`. PASS goes to stdout; FAIL and ERROR to stderr. `<gate-name>` is `[A-Za-z0-9][A-Za-z0-9._/-]*` (`harnesslib/result.py`, `RESULT_RE`): no `:` and no spaces. A line with any other name is not a result line, so a gate named `web-gate:vite` is reported as "no result line" even though it printed one (field report F1).
- A PASS line names what was verified (counts, the mutation proven). "OK" alone is not a receipt. **These two are for the gate's author.** The runner accepts any text after the name, takes the last result line when there are several, and accepts output after it, with a note (`output continued after the result line`).
- A FAIL line names the rule broken and what would fix it, in at most 300 characters. The harness's own result lines (`config`, `content`, `lint`, `log`, `registry`) keep their finding ids when they are cut: an id the cut would lose (`[unknown-field]`, or `bad-mode x2` in a count) is put after the `...`, at most half the line, the rest counted (`result.clip_ids`, 2026-11-14). An id is hyphenated, so a word of the message is not taken for one; an id without a hyphen would have to be listed in `result.SINGLE_WORD_IDS` (none is today), and a control fails if the code gains one that is not. Up to 40 lines of detail may precede it; the runner keeps those 40 lines plus the result line as `retry_input`.
- Two older forms are still accepted: `OK(<name>): ...` and `FAIL(<name>): ...`, printed by two gates in the lab that predate this contract. The runner folds the lines after a legacy FAIL line (they print multi-line messages) into its reason.
- How the runner judges (B1, `harnesslib/gate.py`). The exit code decides the verdict, and the result line must agree with it:
  - exit 0 with no PASS line is **ERROR**: a pass needs a receipt;
  - a result line that contradicts the exit code is **ERROR**: the gate cannot be trusted;
  - a FAIL exit with no result line stays FAIL, with a reason built from the last output line.
  
  The runner looks for the result line on the stream it belongs to first, then on the other one, and notes the mix-up. `harness gate --json` prints `task_id`, `gate` (its name), `verdict`, `exit_code` (0, 1 or 3), `gate_exit` (the raw code), `reason`, `legacy`, `duration_ms`, `signature` and `retry_input`. The log keeps fewer (§3.4).

### 2.4 Rules for gate authors

1. Deterministic: the same tree gives the same verdict.
2. May change only owned files, and only to prove something (a mutation), restoring them and verifying the restore before exit.
3. Checks ownership with a status that includes untracked files.
4. Translates the codes of any tool it wraps (§2.2, D43): in the wrapper, or in the spec's `gate.exit_map`. A wrapper that passes a tool's code straight through must have a map.
5. Ships with controls in `fixtures/<gate-name>/`: one `positive/` case and one or more `negative-<reason-slug>/` cases, each with `expect.json` (`{"verdict": "FAIL", "reason_contains": "<exact text>"}`). **Each negative control asserts its exact reason** (muster lesson): "it failed" is not evidence it failed for the right reason. A gate is not built until `harness selftest` passes its controls.
6. **Judges the commit at `HEAD`, and fails on uncommitted changes** other than the lane's own `.harness/` files. Otherwise a lane that could not commit passes on files no commit holds (field report F16). The runner's result names no commit yet, so the gate's PASS line should name what it judged.
7. **Exempts the lane's checkpoint** (`.harness/checkpoint.md`, §4) from any ownership check against `HARNESS_OWNED`: it is never an unowned change (F2).
8. **Its fixtures obey the rules it guards.** Every record in a fixture must satisfy the product's own rules: a public record has its source, a private one is marked private, and so on. A fixture that breaks a rule pushes the worker to break the rule in the product to get past it (F26; §1.4 rule 3). Give each fixture a control that runs the product's rule check on it.
9. **Runs on macOS's own shell.** That shell is bash 3.2 (no `declare -A`, no `mapfile`), and macOS has no GNU `timeout`; `gate.timeout_s` already bounds the whole gate. A gate kills in a `trap` every process it starts (a dev server, a UI). It also chooses its diff base deliberately: in a fork, `origin/main`, not a local `main` that may be stale (F6).

### 2.5 Hook adapter mapping (Claude Code)

**A project turns the hook on with `mode` and with `outputs`**, which say which files are checked against which rule set; with `outputs` empty, as shipped, the hook answers nothing whatever the mode ([GUIDE.md](GUIDE.md) §6 has a complete example).

| Gate verdict | Hook mode `enforce` | Hook mode `report` |
|---|---|---|
| PASS | exit 0, silent | exit 0, silent |
| FAIL | exit 2, detail and result line on stderr (shown to the model) | exit 0; result line to the user (`systemMessage`), detail and result line to the model (`additionalContext`, marked "not blocking") |
| ERROR | exit 0, result line to the user (`systemMessage`) and to the model (`additionalContext`, framed as not a fault in its work, D38); never blocks, never burns a retry | same |

What exit 2 does depends on the event (Claude Code hooks docs, read 2026-10-24): it **blocks** `PreToolUse`; on `PostToolUse` the tool has already run, so it only shows stderr to the model; it keeps `Stop` and `SubagentStop` running; on `SessionStart` it reaches the user only. So on events where exit 2 does not reach the model, an `enforce` FAIL is delivered as in `report`. Other non-zero hook exits are non-blocking errors. The adapter fails open and says so: a fault inside it is an ERROR message with exit 0. The hook's warning to the user is gone in about a second, so every FAIL and ERROR also goes to the channels in the hook's `notify` setting (D32): `file` (`.harness/notes/hooks.jsonl`, ignored in git), `mac` (a macOS banner), `push` (the model's copy of the note asks it to push the result line to the user's devices). Built in B1 (`harness hook <name>`, `harnesslib/hook.py`); `harness selftest` runs every single-file validate case through a real hook process, and every gate-runner case through the mapping, in both modes, and requires the CLI's verdict back.

## 3. Evidence log

One JSONL file per session, per person, per project: `.harness/log/<YYYY-MM-DD>_<actor>_<session-id-first-8>.jsonl`. One record per line. Separate files mean two people's logs never conflict in git. The scoreboard reads every file (so will the estimator, which is designed, not built). Validated by `harness validate --rules evidence-log` (B0).

- **Written** by the orchestrating session, in the checkout it started in; never inside a lane's worktree (a deleted worktree takes its files with it).
- **Committed** by the person or the orchestrator, with git, once the session's end is logged, on the current branch; pushed only with the person's OK; never by an automatic hook (D18). `harness log end` writes the record and commits nothing. Repos with a PR-only `main` choose "wait for the next commit" or a separate log branch when they opt in.
- **To be ignored by** the dirty-tree and ownership checks a gate makes (`.harness/log/`; the gate's author sees to it), so a session's own log never trips them.
- A session with a `session_start` and no `session_end` (an abrupt end) is flagged by the scoreboard; the next session closes it with `abrupt: true` (`harness log end --session-id <that session> --abrupt --usage session=unknown ...`).
- **Written by `harness log`** (B2), never by hand: `start`, `end`, `reading` (usage and balance readings taken mid-session, so a pace stop can trigger during a session; C2, D67; `--key <provider>` reads the harness's own key's figures from the provider, D69, run by the person, D68 (6)), `override` (D65, below), `attempt` (takes `harness gate --json` directly) and `append` (any record type as JSON). It fills the common fields: `ts` now, `session_id` from `--session-id`, `HARNESS_SESSION_ID` or `CLAUDE_CODE_SESSION_ID`, `actor` and `machine` from the identity file (D33), `project` from `.harness/project.json` `"project"` or the checkout's folder name. A session ID starts with 8 lowercase hex characters; an actor is letters, digits and hyphens: both name the file. A record is appended only if it passes the rule set and the session's order (one `session_start`, first; nothing after `session_end`); the order is that of the file, so two session IDs with the same first 8 characters count as one session. Otherwise nothing is written, FAIL when the record is wrong and ERROR when it could not be built (D34). Appends hold an exclusive file lock, so parallel writers in one session keep whole lines.
- **Identity file** (D33), one per person per machine, never committed: `~/.config/harness/identity.json` (or the path in `HARNESS_IDENTITY`), `{"actor": "Alex", "machine": "dev-host"}`. A usage reading is `--usage [provider[/plan]:]window=pct[@reset]`, where `reset` is when the window next resets as the meter shows it (`HH:MM`, the next such time, or an ISO time with an offset); a rolling window's reset moves, so it comes with the reading (D67), and one further away than the window's `hours` is refused (ERROR). A reading without a reset is accepted; its age is then all the scoreboard can show. A balance reading is `--balance provider=usd` (D66), for a provider paced on a balance. The provider defaults to the one that bills the session's model (`--model` on `start`, the `session_start` record's model on `end`), the plan to that provider's `plan` in the registry, which a person sets in their personal layer (D50 item 2). An older identity file's `"plan": {"provider", "plan"}` is still read when the registry gives neither.
- **Overrides** (D65): `harness log override --provider <p> --window <w> --reason "..." [--until HH:MM|ISO]`, recorded only on the person's word in the conversation. It expires at the window's next reset: a weekly or daily window's from the registry, a rolling window's from the reset given with its latest reading. `--until` sets an earlier end, or the end when the reset is unknown (for a rolling window at most its `hours` from now); a later one FAILs (`override-too-long`), and so does a provider or window with no pace window (`no-window`; a balance stop is never overridden, D66) or an unknown reset with no `--until` (`reset-unknown`). When a weekly or daily reset is unknown, `--until` may be at most 7 days or 1 day away. The reading that gives a rolling window's reset must be the same person's.
- **Read by `harness scoreboard [--json]`** (B2): sessions with their usage changes, the pace lines per window and balance (C2: active overrides marked, overrides counted over 7 days), a `<provider>:key` line for a provider with a key in the registry (D69: what is left of the key's cap, its use today, days to its expiry, a warning within `expiry_warn_days`, a stop once expired; never fed into the balance), first-try pass rate per (model, effort, task type) (D90), gate verdicts and ERROR rate, kill rules and `coached_instead_of_killed`, and fields null in each of the last 3 sessions (B2's kill criterion). The definitions are in the text at the top of `harnesslib/scoreboard.py`. **When the logs are more than one person's, each person gets their own lines**, `openai:weekly (Alex)`, and a balance they gave no reading of is unknown: nobody's reading, balance or override stands for another's. A session is a person's: the same session ID in two people's logs is two sessions. Readings count only in the record types that §3.3 gives them to. The log cannot tell whether two people share an account, so spending on a provider counts against each person's balance. Without a readable registry the scoreboard says so and prints the rest: usage readings appear as they were logged, with no pace line or stop level, and there are no balance or key lines.

### 3.1 Fields common to every record

`schema_version` (1), `record_type`, `ts`, `session_id`, `actor` (a person's name, or a script name), `machine` (`dev-host`, ...), `project`. Optional on any record: `notes` (free text for people; never parsed).

### 3.2 Measured groups and the source rule

Measured numbers live in groups with a `source`:
- `usage`: `source` ∈ `completion_report`, `sdk_result`, `cli_stream`, `api_response`, `reported_by_user`, `unavailable`; fields `input_tokens`, `cached_input_tokens`, `cache_creation_tokens`, `output_tokens`, `reasoning_tokens`, `total_tokens`, `tool_uses`, `duration_ms`.
- `cost`: `basis` ∈ `plan`, `metered`, `unavailable`; `cost_equiv_usd` (list-price equivalent on plan-billed lanes; not money spent), `spend_usd` (money actually charged; metered only), optional `provider` (the pool the attempt billed; `harness log attempt --provider`). **`harness log attempt` writes the `provider` of every metered attempt** (D82, RV-1): `--provider`, else the task record's `routing.provider`, else the one provider that holds the model. When that is a plan which spills at its limit (`at_limit`, §6), the pool it spills to is written instead. One the registry does not have, or that cannot be told, is refused. A record can still lack it (an older one, one written with `append`, or one written when the registry could not be read). The scoreboard then takes what the log held by that time, never a later record: the task record its own session had written, else the model's provider together with those that other sessions' task records of that time name. Another session's record can add a doubt but never settles it alone, since a merge may have brought it in later. Where that leaves several, or one the registry does not have, or none, the balance is unknown, never zero spent. Metered money on a plan that spills counts against the pool it spills to. A decision's cost counts for the `provider` in its `cost`. Spending in the same second as the balance reading counts, unless the same log holds it before the reading.
- `plan_usage` (list): `provider`, `plan`, `window` (`session`, `weekly`, ...), `pct`, `source` (normally `reported_by_user`: no model can see the plan's meter), optional `resets_at` (ISO time; the reset given with the reading).
- `balances` (list, D66): `provider`, `usd` (money left on a prepaid account), `source` (`reported_by_user`, `api_response`, `unavailable`).
- `keys` (list, D69): the harness's own API key, as the provider reports it, never the account balance: `provider`, `source` (`api_response` only), `limit_usd` (the key's cap), `limit_remaining_usd`, `limit_reset` (e.g. `daily`), `usage_usd`, `usage_daily_usd`, `expires_at` (ISO time or `null`), `is_management_key` (must be `false`: rule `management-key`, D68 (2)). Each is `null` when the provider reports none. Written only by `harness log reading --key <provider>`: the key is read from the Keychain entry in the registry (`providers.<name>.key.keychain`), sent only to the registry's https `url` with no proxy and no redirect followed, and never written, printed or put in an error message; failures report a status code or an error kind, never the response body.

`ts` and the other times are `YYYY-MM-DDTHH:MM`, seconds optional, with an offset written `Z` or `+HH:MM` (`+0000` is refused).

**Rules (enforced by the validator):** a group with any non-null number has a `source` (or `basis`) other than `unavailable`; a group whose source is `unavailable` has only `null` numbers; numbers are never negative; `pct` is 0 to 100. A tokens count of exactly 0 with a real source is allowed but flagged as a warning.

### 3.3 Record types

| `record_type` | Required fields beyond the common ones |
|---|---|
| `session_start` | `orchestrator` (`human`, `script`, `claude-code`, `codex`, `antigravity-cli`; `gemini-cli` kept for older records), `model`, `effort`, `plan_usage`, `goal`; optional `balances`, `swap_used_mb`, `concurrent_activity` |
| `session_end` | `plan_usage`, `deliverables` (paths), `concurrent_activity`, `abrupt` (bool; true when written afterwards by a later session); optional `balances`, `swap_used_mb`, `notes` |
| `usage_reading` | `plan_usage`, `balances` (either may be empty, not both, unless `keys` is given; C2, D67); optional `keys` (D69) |
| `override` | `provider`, `window`, `reason` (the person's), `expires_at` (ISO time; D65). `actor` is who gave the word |
| `estimate` | `estimate_id`, `task_ids` (one or more), `agents` (1 or more), `expected_tokens_floor`, `basis` (which past records; not empty), `approved_by` (`null` until approved), `approved_at` |
| `task` | `task_id`, `spec`, `family`, `task_type`, `routing` (`provider`, `model_id`, `spawn_alias`, `effort`, `engine`, `override`), `review_tier`, `estimate_id` |
| `attempt` | `task_id`, `attempt` (1 to 8), `engine`, `model_reported`, `usage`, `cost`, `gate` (`verdict`, `reason`, `duration_ms`; optional `name`, `signature`: 16 lowercase hex, D39), `outcome` (`pass`, `retry`, `escalate`, `kill`, `abandon`; `pass` only with a PASS gate verdict, rule `pass-without-gate-pass`, D35), `kill_rule` (`null`, `max_attempts`, `same_error_3`, `error_cycle`; the due rule by default, D40), `same_error_as_previous` (bool or `null`; computed from the signature, D39), optional `same_error_count` (1 or more, or `null`) and `error_cycle` (`null`, 2, 3) (computed, D40), optional `same_error_stated` (the orchestrator's view, bool), `coached_instead_of_killed` (bool; required true to log `retry` when a kill rule is due) |
| `decision` | `decision_id`, `kind`, `primitive` (`choice`, `score`, `yesno`), `question_sha256` (64 lowercase hex), `options`, `answer`, `probabilities`, `lobe`, `fallbacks_used`, `latency_ms`, `cost`, `outcome` (`null` until known), `outcome_source` |
| `review` | `task_id`, `reviewer` (`person`, `agent`, `model`, `provider`), `writer_provider`, `tier`, `minutes`, `corrections` |

`coached_instead_of_killed` is the honest field ("apply the kill rule to yourself"): it records the times the orchestrator kept going past a kill rule.

**Checked only for being there:** `routing`'s fields other than `override`; `reviewer`'s four fields, `writer_provider` and `corrections`; a decision's `options`, `answer`, `probabilities`, `fallbacks_used`, `outcome` and `outcome_source`. Any value passes. A field a record type does not have is kept and not reported.

### 3.4 What is checked, and by which command

The rule set above holds for every record. The rest depends on how the record was written:

| Written by | Also checked | Not checked |
|---|---|---|
| `harness log attempt` | The kill rules, from the earlier attempts of the same task in the same session's log: the same error 3 times, a cycle of two or three errors (A-B-A-B, A-B-C-A-B-C), attempt 8. A `retry` when one is due needs `--coached`. The provider of a metered attempt is known and in the registry, when the registry can be read | The attempt number is the caller's: a number used twice is accepted. The order's `budget.max_attempts` is not read. That the gate's JSON came from a gate: a file with a task ID and a verdict is enough |
| `harness log override` | The provider and window are in the registry; the end is no later than the reset | |
| `harness log start`, `end`, `reading` | At least one reading; plan names; how far away a reset may be | |
| `harness log append` | **Nothing more.** An empty `usage_reading`, an override for a provider that does not exist, a metered attempt that names no pool, a kill rule with `coached_instead_of_killed` false: all are accepted, so use the command made for the record where there is one | All of the rows above |

- An ERROR attempt can be logged. It is left out of the kill counts and of the first-try rate; whether it takes a number is the caller's choice.
- Of the gate's output, an attempt keeps `verdict`, `reason`, `duration_ms`, `name` and a `signature` computed again. `gate_exit`, `exit_code`, `legacy` and `retry_input` are not kept.
- An append is refused when a line of the log is not UTF-8, not JSON or not an object. A line that is an object and breaks the rules does not stop it: `harness validate` and the scoreboard report it.

## 4. Checkpoint

Per lane, at `<worktree or lane folder>/.harness/checkpoint.md`. Never named `HANDOFF.md`: projects use that name for other things. Overwritten in place, never appended. A handoff between sessions is the project's own document, not this file.

```
# Checkpoint: <task-id>
Updated: <ts> · Attempt: <n> · Tool calls: <n or unknown> · Status: running | blocked | done
## Done
- <item>: evidence <path, or the command and what it printed>
## Partial output
- <path>: <what is in it>
## Next
<the next concrete step, naming a file or a command, specific enough for a stranger>
## Blockers
- none
```

**`harness checkpoint` checks** (B7; designed, not built): the file exists once the lane passes `checkpoint_every_n_tool_calls`, or whenever a lane stops without a PASS; the heading, the `Updated` line and all four sections present; `Next` has at least 40 characters and contains a path or a backticked command; every path under "Partial output" exists; `Updated` is within the run. Mapping-run evidence: once this protocol existed, every later lane produced a checkpoint, and a lane cut off by a usage limit was resumed from one.

## 5. Research lane record (first family rule set)

The record schema of the lab's first research run (its brief is not published here), made executable as `harnesslib/rules/research-lane.json` (B0):
- The file is a JSON array of records, a single one too.
- Required top-level keys: `id`, `name`, `url`, `repo_url`, `category`, `tier`, `summary`, `facts`, `scores`, `lessons`, `techniques`, `sources`, `not_verified`.
- `id` is a lowercase hyphen slug; unique across every lane file given in one call (the claim registry). Give each file its own name: a repeat is missed when two files have the same file name and hold it at the same position.
- `facts` holds `status` (with `state`), `license` (with `borrowability`), `geometry` and `scale`. `scores` holds these ten and no other: `terrain`, `hydrology`, `climate`, `gis`, `human`, `integrability`, `game_map`, `worldbuilding_ai`, `output_quality`, `community`. Each has `score`, `confidence`, `evidence` and `source_urls`, also when the score is `null`.
- Fixed values for `category`, `tier`, `facts.status.state`, `facts.license.borrowability`, `facts.geometry`, `facts.scale` and `confidence` (`high`, `medium`, `low`, `null`): the lists are in the rule file.
- Dates are `YYYY-MM-DD` or `null`. Each `sources[].url` is a web URL or a local file path (`file:///`, absolute, `./`, or repo-relative with a folder; a file at the root is written `./reed.md`); score `source_urls` are web URLs only (D22). Of a web URL only the start is checked: `http`.
- A repo-relative citation must resolve in git, exactly, and the file must itself contain a source URL (D23). What each outcome is:

  | The citation | Result |
  |---|---|
  | Not tracked by git, in another letter case, outside the repository, not in the commit it names, or a file that reads as UTF-8 without `http://` or `https://` in it, in lower case (nothing after that is checked) | FAIL |
  | The commit it names is not in this clone; the file is upstream and not pulled; there is no git repository | ERROR |
  | An absolute path or `file:///` | Warning, and the file is not looked for; FAIL with `--shared` or `"shared": true` |
  | A file that is not UTF-8 | Warning |
  | A tracked file that is gone from disk or may not be read, with no commit named | Passes, with no warning: its content is not read |

  With a commit named, the file is read as that commit holds it. **With none, it is read as it is on disk**, so a URL that was never committed counts.
- Each `scores.<criterion>.score` is an integer 0 to 5 or `null`. **A non-null score needs a non-empty `source_urls` and non-empty `evidence`.** This is the rule one lane broke 182 times by storing "not applicable" as an unsourced 0.

The smallest valid file, `lane.json`:

```json
[{
  "id": "moss", "name": "Moss", "url": null, "repo_url": null, "category": "other", "tier": "light",
  "summary": "One line on what it is.",
  "facts": {"status": {"state": "unknown"}, "license": {"borrowability": "unclear"}, "geometry": "unknown", "scale": "unknown"},
  "scores": {
    "terrain":          {"score": 3, "confidence": "medium", "evidence": "What was seen.", "source_urls": ["https://example.com/moss"]},
    "hydrology":        {"score": null, "confidence": null, "evidence": null, "source_urls": []},
    "climate":          {"score": null, "confidence": null, "evidence": null, "source_urls": []},
    "gis":              {"score": null, "confidence": null, "evidence": null, "source_urls": []},
    "human":            {"score": null, "confidence": null, "evidence": null, "source_urls": []},
    "integrability":    {"score": null, "confidence": null, "evidence": null, "source_urls": []},
    "game_map":         {"score": null, "confidence": null, "evidence": null, "source_urls": []},
    "worldbuilding_ai": {"score": null, "confidence": null, "evidence": null, "source_urls": []},
    "output_quality":   {"score": null, "confidence": null, "evidence": null, "source_urls": []},
    "community":        {"score": null, "confidence": null, "evidence": null, "source_urls": []}
  },
  "lessons": [], "techniques": [], "sources": [{"url": "https://example.com/moss"}], "not_verified": []
}]
```

## 6. Registry: providers, engines, models, lanes (D48)

What the harness can run, as data, so a new model or subscription is an entry, not a code change. `registry_version` 1. Checked by `harness registry` (exit codes as §2.2); the check ids are listed in `harnesslib/registry.py`.

**Layers**, merged in order, later wins; objects merge by key, `null` removes a key, anything else replaces:

| Layer | Path | Holds |
|---|---|---|
| harness | `harnesslib/policy/registry.json` (or `HARNESS_POLICY_DIR`) | What ships with the harness; it enables no provider (D56) |
| project | `<project>/.harness/registry.json`, committed | A project's own models and lanes, or overrides |
| personal | `~/.config/harness/registry.json` (or `HARNESS_CONFIG_HOME`), never committed | What this person's subscriptions and keys allow, with their plan names, window resets, stop levels and balance reserves: e.g. a person on an OpenAI plan sets `{"providers": {"openai": {"enabled": true, "plan": "...", "at_limit": "stop", "pace": {"windows": {"weekly": {"reset": {...}}}}}}}` |

The layers are read by the shared loader (§7); `harness config show registry` prints each value with the layer that set it. A personal layer may add providers, models and lanes, but may not change a **guard field** on an entry an earlier layer defined (D63): a model's `choose` or `provider` (an entry is held to the earlier entry with its key; a new key is matched by its exact ID, so re-adding a model under another key does not escape, and when an earlier layer holds that ID on more than one provider, the new entry must agree with one of them, RV-7), a provider's `billing`, `spend_needs_approval` or `key` (where the harness's key is read from and sent to, D68). The check FAILs such a layer (`personal-loosens`), and it is not applied.

**Sections:**

| Section | Entry fields |
|---|---|
| `providers` | `label`, `billing` (`plan` or `metered`), `enabled`, `spend_needs_approval` (must be `true` when metered, D6), optional `plan` (the plan's name in usage readings, a slug such as `max`; personal), exactly one **pace form** when enabled (D52; `unpaced-provider` otherwise; read by the scoreboard), `notes`. Pace forms: `pace` for a plan pool, `{"windows": {<name>: {...}}}` keyed by window name so a personal layer overrides one value (D67), each window `kind` (`weekly` with `reset` {`weekday`, `time` HH:MM, `zone` from the tz database}; `daily` with `reset` {`time`, `zone`}; `rolling` with `hours`, and no reset, which comes with each reading), optional `slack_pct` (the D19 line, weekly or daily only) and `stop_pct` (no new fan-out at or over it); `balance` for a prepaid metered account (D66), `{"reserve_usd", "max_age_days"}` (default 7); or `"unpaced": "<reason>"`. `at_limit` (D83, RV): what an enabled plan does at its limit, `"stop"` or `{"spill_to": "<provider>"}` naming a metered provider with a `balance`; an enabled plan without it FAILs `limit-unstated`, a bad one `bad-limit`; a spilling plan's pace line says, at its stop, that further use is metered spend needing the person's go (D6). Optional `key` (D68, D69): the harness's own API key, `{"keychain": {"service", "account"}, "url" (https), "timeout_s", "expiry_warn_days"}`, read by `harness log reading --key <provider>`; checked as `bad-key`, and a guard field. A budget per period (`spend`) is designed, not built. The old `weekly_reset` and `pace.slack_pct`/`session_stop_pct` FAIL as `moved-key`. Resets, stop levels and the reserve are personal. Bounds: `hours` above 0 and at most 168; `slack_pct` and `stop_pct` 0 to 100; `weekday` in lowercase (`monday`); `reserve_usd` 0 or more; `max_age_days` above 0; a key's `timeout_s` above 0 and at most 120, `expiry_warn_days` 0 or more. Provider, plan and window names are lowercase slugs |
| `engines` | `kind` (`native`: a Claude Code subagent; `scripted`: a launcher starts the worker), `providers` it can run (one or more), `status` (`built` or `planned`), optional `model_prefix`, `notes` |
| `models` | One ID may sit on two providers (a plan pool and an API pool); the lookup from a model to its pool then answers unknown, and a usage reading or spend attribution names its provider: `harness log` refuses a bare `--usage weekly=...` for such a model (D82). A lane whose model is `unverified` is not runnable: `harness registry` says why (D86). Keyed by the exact ID the engine is given (or any unique name, with the ID in `id`). `provider` (the pool that bills it), `vendor` (who trained it; default the provider; review routing compares this), `alias` (the spawn alias, if any), `efforts` (the levels it takes, from `low`, `medium`, `high`, `xhigh`, `max`; `[]` when effort is not a setting, e.g. agy's Gemini IDs carry it), `status` (`active`, `unverified`, `retired`), `choose` (`policy`, or `person` for models only a person picks per task, such as `claude-fable-5-1`, D14: a lane may not name one, `person-only-model`), optional `price_usd_per_mtok` (`input`, `output`, optional `cached_input`, `cache_write`; dollars per million tokens) with required `price_source` and `price_checked` (write YYYY-MM-DD; `bad-price`), warned when older than the top-level `price_max_age_days` (default 30; `price-stale`), `notes` |
| `lanes` | Named by model and effort (`sonnet-medium`). `engine`, `model` (a `models` key), `effort` (one of the model's `efforts`, or `null` if it has none; a native lane must pin one, D41), `use_for`, optional `prompt` (a file relative to the layer that sets it; default `harnesslib/policy/lane-prompt.md`), optional `agent` (extra subagent frontmatter: `tools`, `disallowedTools`, `maxTurns`, `permissionMode`, `skills`, `isolation`, `color`, `background`, `omitClaudeMd`, `memory`) |

A lane is **runnable here** when its provider is enabled, its engine is built and its model is `active`, neither `unverified` nor `retired` (`harness registry` shows this per lane). `harness registry sync` renders every native lane whose engine is built to `<project>/.claude/agents/harness-<lane>.md`, from the **committed layers only** (D64; a personal layer that cannot be read is still an ERROR, though nothing is taken from it): the files are committed, so they never depend on whose personal layer ran the sync, and whether a lane is runnable for a person is decided when a lane is chosen (`harness route`, B4, and the spawn hook, B5; neither is built). It removes generated files whose lane is gone; files without the generated marker are never touched, and one in a lane's way stops the sync. `sync --check` changes nothing and FAILs on drift. A file or folder there that `sync` cannot read is ERROR before anything is written: it may be a person's own (2026-12-23). A lane file it cannot write or remove (a sandbox that refuses `.claude/agents/`, a folder that is a file) is ERROR, exit 3, naming the file and how many were written before it, never a traceback (2026-11-14). Claude Code picks up edited agent files within seconds; a new `.claude/agents/` directory needs a restart.

**Adding things:** a new model from an existing provider is one `models` entry, plus a lane if policy should use it. A new subscription is a `providers` entry, an `engines` entry (its launcher is code, and stays `planned` until built) and its models. A model that should stop being used gets `"status": "retired"`; any lane still on it then fails the check.

## 7. Configuration: layers and `harness config` (D50, C1)

Every config name is one JSON file per layer, merged by the loader in `harnesslib/config.py`: later wins; objects merge by key, `null` removes a key, anything else (lists included) replaces.

| Layer | Path | Committed |
|---|---|---|
| harness | `harnesslib/policy/<name>.json` (or `HARNESS_POLICY_DIR`) | with the harness |
| project | `<project>/.harness/<name>.json` | with the project |
| personal | `~/.config/harness/<name>.json` (or `HARNESS_CONFIG_HOME`) | never; applies to every project on the machine |

**No link in a committed layer (D105).** A harness or project layer that is a link, or whose folder is one (`harnesslib/policy/`, the project's `.harness/`), is refused before it is read: `layer-link`, a load error, so a command that needs that name ERRORs (exit 3). Three go on without it: the hook reports the ERROR and exits 0 (§2.5); the scoreboard says the registry is unavailable and prints readings as logged, with no pace, balance or key lines; `harness log` treats the registry as empty, so it accepts a metered attempt whose provider it cannot tell (the scoreboard then shows the balance as unknown). A dangling link is refused too, never taken for an absent layer. A commit shows a link's target path, not the settings it points at. The two places that read `.harness/project.json` without the loader (`harness log`, which finds the checkout by it, and `harness validate`, which reads its `shared` flag) refuse a link there the same way. Folders above a layer's own folder are not checked: the harness's own folder is where its code runs from, so a link there moves the code with its policy, and the folders that hold a repository belong to the machine, not to a commit (on macOS even `/tmp` is a link). A personal layer may be a link; one whose target is missing is reported unreadable and not applied, never taken for no layer.

**The ownership rule.** Each name has one owning module, and the loader has no other per-name code. The owner supplies `config_check` (the merged result), `config_personal_check` (what a personal layer may not do), optionally `config_prepare` (annotate a layer as it is read) and `CONFIG_OPT_IN` (nothing is in effect without the project layer). Names: `project` (owner `harnesslib/project.py`), `registry` (owner `harnesslib/registry.py`, §6), `lint` (owner `harnesslib/lint.py`, §1.3; a personal layer may only tighten it), `gate` (owner `harnesslib/gate.py`, §2.1; a personal layer may only drop names from `env.pass` or lower the output cap), `content` (owner `harnesslib/content.py`, §8; the terms are set in a personal layer only). Later: `routing` (B4), `lobes` (B9).

**At run time** a personal layer that breaks a rule or makes the merged result invalid is **not applied**; the committed layers are used. `harness config check` FAILs it with its reason. One that **cannot be read** (not JSON, a link to nothing) is an ERROR there, and each command has its own answer:

| Command | A personal layer it cannot read |
|---|---|
| `harness gate`, `harness hook` | Not applied: no personal file can switch a gate off, or make a hook ERROR (which fails open) |
| `harness lint`, `harness registry` (and `sync`), `harness content` | ERROR, exit 3 |
| `harness scoreboard` | Says the registry is unavailable; readings as logged, with no pace, balance or key lines |
| `harness log` | Treats the registry as empty: plan names must be given, and pools are not checked |

**`harness config [show|check] [<name>] [--json]`.** `show` prints the values in effect, each with the layer that set it (`hooks.post-tool-use-validate.notify = ["file", "push"]  [personal]`), and removals. Two things it leaves out: a top-level `notes`, in the text form, and the values of `content`'s `terms` and `notes`, in both forms (§8). `check` prints the findings only. No name means every name. Result line `PASS|FAIL|ERROR config: ...`, exit codes as §2.2. `--json` gives, per name: `in_effect`, `personal` (absent, applied, not applied and why), `values`, `sources` (dotted path to layer), `removed`, `findings`.

**`project.json`.** Keys: `project` (the name logs carry), `shared` (absolute paths are errors), `notes`, `hooks.<name>`: `mode` (`off`, `report`, `enforce`), `notify` (from `file`, `mac`, `push`), `outputs` (`[{"glob", "rules"}]`). The harness layer ships every hook `off`. Rules, each a check with a control:
1. The project layer's presence opts a project in; without it nothing is in effect, whatever the personal layer says (§16 rule 1).
2. A personal layer may set `hooks.<name>.notify`, raise `hooks.<name>.mode` and hold its own `notes`, nothing else (§16 rule 2): lowering a mode, including by removing the hook (`personal-lowers-mode`), or any other key (`personal-not-allowed`) is a project change, made in a commit. A personal layer that adds a push notice: `{"hooks": {"post-tool-use-validate": {"notify": ["file", "push"]}}}`.

The tool's messages call these two `§16 rule 1` and `§16 rule 2`, after the section of the design document that states them.

Other checks: `bad-shape`, `unknown-hook`, `bad-mode`, `bad-notify`, `bad-outputs`.

## 8. Content gate and `harness content` (D96 (D8); built 2026-12-17)

**What it is for.** Before a repository is shown to other people, nothing in it may name what a person keeps private: an account, a home path, a private project. `harness content check` looks for a person's list of such terms.

**The `content` config name** (§7), three layers:

- `terms`: **the personal layer only** (`~/.config/harness/content.json`). The list is itself the private information. Each item is a string, or `{"term": "...", "word": true, "case_sensitive": true}`. A term matches anywhere in a line, in any letter case (ASCII letters are folded; others match as written). `word` asks that no ASCII letter, digit or underscore touch it; `case_sensitive` asks for the exact case. At least 3 characters, no space at either end, no line break, and text that can be written as UTF-8. Terms are numbered from 1 in the order written.
- `notes`: free text, in any layer.
- `exclude`: the harness and project layers only. Path patterns, from the root, that are not read. A personal layer may set `terms` and `notes` and nothing else. **In a git checkout the patterns must be the project's own, in a `content.json` that is staged just as it is on disk.** Anything else is an ERROR (`exclude-not-staged`), an unstaged change to that file's `notes` included, since the next commit could hold the file and not the reason it was skipped. Patterns, and the paths given to the command, limit what is read of the current tree; they do not limit `--history`.
- A harness or project layer that holds `terms` (an empty list aside) is a FAIL (`committed-terms`) before anything is read and before any other fault of the config, whatever a later layer sets or takes away: the commit still shows them. `harness config check content` reports it too.
- A layer of this config that names a key twice in one object is an ERROR (`key-twice`): only the last would count, and a list could go unread.
- A key this config does not have is an error (`unknown-key`), counted and never named: it may be a misspelt `terms`. A key that starts with `_` is let through.
- `harness config show content` and its `--json` print how many terms and exclusions are in effect, never what they are, and not the notes (an owner's `CONFIG_PRIVATE` paths): an excluded folder is often named after what is private. They print no key under `terms` or `notes` either (a list written in the wrong shape has terms for keys), and no key this config does not have (`(other keys) = <not shown>`). A key the personal layer may not set is counted, not named.
- **No message names this machine's path to a layer.** A home folder or a checkout's folder may itself be private, so the layers are called `harnesslib/policy/content.json`, `.harness/content.json` and `~/.config/harness/content.json` (`$HARNESS_CONFIG_HOME/content.json` when that is set).

**What is read.**

- In a git checkout: every file git tracks under the root or under the paths given, binary files included, **as it is staged**, which is what the next commit will hold; and, where the file on disk differs from that (a change not yet staged, a filter), as it is on disk too. Each file's own path is read. A tracked link is read as the path it points at. Untracked files are not read. Where the file on disk has CRLF line ends and the staged one LF, and nothing else differs, it is reported once; the other way round it is reported twice. A merge under way lists a path once a side; each side is read, and a hit is reported once.
- A path given is taken from the current directory and as written, never as a git pattern or an option. A folder on the way to it that is a link is an ERROR (`bad-path`), and so is a link named with a `/` after it: what is there is not what git tracks under that name. A tracked file whose folder has become a link on disk is read as staged only (`staged, not on disk`), as git itself sees it.
- git is run on the repository at the root. `GIT_DIR`, `GIT_WORK_TREE`, `GIT_OBJECT_DIRECTORY`, `GIT_ALTERNATE_OBJECT_DIRECTORIES`, `GIT_COMMON_DIR`, `GIT_NAMESPACE` and the three `GIT_*_PATHSPECS` settings are set aside when inherited (a hook sets some). `GIT_INDEX_FILE` is followed when it names an index in this repository's own git folder, where git makes one for `git commit -a` or a commit of some paths. One elsewhere is an ERROR (`index-elsewhere`), unless it is another checkout's: `GIT_DIR` names another repository, or the command was started in another checkout whose git folder holds that index (a main checkout's hook that checks a linked worktree with `--root`). A hook that changes into the other checkout first has to take the setting out itself: `env -u GIT_INDEX_FILE`. Nothing is fetched and nobody is asked for a password: in a partial clone, an object that is not here is an ERROR.
- A root that is not a git checkout is walked, `.git` folders skipped. A link to a folder is read as a link and not entered.
- A submodule is another repository: ERROR (`submodule`) unless a committed layer excludes it.
- **Reading nothing is an ERROR (`nothing-read`), never a PASS:** a path git tracks nothing under, an empty folder, every file excluded.
- With `--history`, what git holds, each object once: every commit (author, committer, other headers, message), every file as stored (so one later removed is found, and a binary one), **every full path a commit read held**, folders from before a range included (so a term of several folders, such as a home path, is found in a path that was later removed; a term in a folder's name is reported once, at that folder, not for all it holds), every annotated tag, and **the name of every ref**. The default is every branch and tag, local and remote-tracking, and `HEAD`. `--range` narrows it to a commit or a range such as `A..B`; `--range=--all` adds the other refs (notes, the stash), and `--branches`, `--tags` and `--remotes` are taken too. Any other option in `--range` is refused (`bad-range`): one could write a file. The names of all refs are read whatever the range. A commit or tag that names an encoding for its text is read as its bytes and as that text; the encodings read are UTF-8, ASCII, ISO-8859, Windows-125x and KOI8-R, -T and -U, and any other is an ERROR (`encoding`). So is a range that starts with `^`. A range that holds no commit (written backwards, empty, a set of refs with nothing in it, a folder's name) is `nothing-read`. Replaced objects and grafts are not followed. A shallow clone is an ERROR (`shallow`). A file still in the tree is reported twice, as the file and as history.

**What is printed.** Two places that read alike once their terms are covered are numbered, `(place 1 of 2)`. One line a hit: `error <path>:<line>: term <N> [private-term]` (the staged form, where it differs, as `<path> (staged)` or `<path> (staged, not on disk)`); `error <path>: term <N> [private-term-path]`; and under `[private-term-history]`: `error commit <sha> <author|committer|header|message>: term <N>`, `error history <path> (blob <sha>):<line>: term <N>`, `error history path <path> (tree <sha>): term <N>`, `error tag <sha>: term <N>`, `error ref <name>: term <N>`. **A term is never printed.** A path that holds one is printed with `<term N>` in its place; where terms overlap or touch, one mark covers them all, under the lowest number. A character that is not printable is written as an escape, so a path cannot start a line of its own. Arguments that were not understood are not repeated. At most 200 lines are listed in text; `--json` carries every hit as `{id, where, line, term}`, with `files`, `excluded`, `commits` and `terms` when something was read; a wrong config carries `findings`; a layer that cannot be read gives `verdict` and `result` alone, and committed terms give an empty `hits`. Options are not shortened (`--jso` is not understood).

**Result.** `PASS|FAIL|ERROR content: ...`. FAIL: a term was found, or a committed layer holds terms. ERROR: nothing could be judged. That is: **no terms in effect** (`no-terms`; a gate with an empty list would pass everything); a config that is wrong (`bad-term`, `bad-exclude`, `bad-shape`, `unknown-key`, `personal-not-allowed`) or cannot be read (`key-twice` among the reasons); an exclusion that is not staged (`exclude-not-staged`); an index that is not this repository's (`index-elsewhere`); arguments not understood, or `--range` without `--history` (`bad-arguments`); a path that does not exist or is outside the root (`bad-path`); `nothing-read`; `submodule`; a file or folder that cannot be read, or is neither a file nor a link; and with `--history`: no git checkout, a repository that is not SHA-1, `shallow`, `bad-range`, `encoding`, a range or an object git cannot read.

**In CI.** The list is written from an encrypted secret to a temporary folder, and `HARNESS_CONFIG_HOME` points at it. The checkout must hold the whole history (`fetch-depth: 0`). Not built here: the workflow belongs to the repository that runs it.

**Limits.**

- It finds the terms it is given, as written. Not a term split across lines, in a file kept in another text encoding than the list's (UTF-16, say), encoded (base64, compressed files, images) or paraphrased.
- It was made for a branch before it is published. In a pre-commit hook it reads the index the commit is made of, and the files on disk as well, so it can report a term that this commit does not hold.
- Not run on Windows. Known there: a file name with a lone surrogate would end in a traceback, and four controls write names Windows does not allow.
- A finding names its object by the first ten characters of git's name for it. Someone who can guess a file's whole content can confirm the guess from that name; the object is in the repository being judged in any case.
- `harness config` (the other command) does repeat an argument it does not understand.
- Not read: a submodule's own history; objects no ref reaches (they are not sent to a clone, but a host may keep them); a host's own refs for pull requests unless they were fetched.
