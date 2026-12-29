# Command reference

Every command the tool has, the step of the build that added it, and its state; `harness <command> --help` lists every option. Ids such as `D43`, `B2` or `F01` refer to the decision log and build plan of the private lab repository where the tool was made; they are not published here. Nor is `HARNESS_DESIGN.md`, which the text and the code's comments name. The contracts are: [CONTRACTS.md](CONTRACTS.md). Python 3.11 or later, standard library only.

## Built

| Verb | Step | Status |
|---|---|---|
| `harness validate <file>... --rules <set> [--root DIR] [--shared] [--max-findings N]` | B0 | built; rule sets `research-lane`, `evidence-log` |
| `harness gate <spec> [--worktree DIR] [--export-dir DIR] [--max-lines N] [--json]` | B1 | built; accepts the legacy `OK(`/`FAIL(` result forms; applies the spec's `gate.exit_map` (D43); the gate gets an allowlisted environment plus the spec's `gate.env`, and its captured output is capped (the `gate` config name; F01, I11, RV) |
| `harness hook <name>` (hook input JSON on stdin) | B1 | built; one hook, `post-tool-use-validate`; a project turns it on in its own settings, `mode` and `outputs` both (GUIDE.md §6) |
| `harness log start\|end\|reading\|override\|attempt\|append` | B2, C2 | built; appends one validated evidence-log record (CONTRACTS.md §3); `reading` takes usage and balances mid-session, `override` lifts one window's pace line on a person's word; what each checks is in §3.4; identity from `~/.config/harness/identity.json`, usage plan names from the registry |
| `harness config [show\|check] [<name>] [--json]` | C1 | built; every setting from three layers (harness, project, personal) with the layer each value came from; personal-layer rules (CONTRACTS.md §7) |
| `harness content check [<path>...] [--history] [--range R] [--json]` | D96 (D8) | built 2026-12-17; the content gate: a person's private terms, listed only in their personal `content.json`, are looked for in every tracked file (as staged, and as on disk where that differs), in file paths and, with `--history`, in everything git holds for every branch and tag: commits, files as stored (removed and binary ones too), names, tags and the refs' own names. It says where a term is (`file:line: term N`), never what it is. ERROR when no terms are in effect or nothing was read. Contract: CONTRACTS.md §8 |
| `harness registry [show [--json]\|sync [--check]]` | D48 (part of B4, early) | built; providers, engines, models and lanes from three layers; `sync` writes the native lanes to `.claude/agents/` from the committed layers (D64) |
| `harness lint [<spec\|dir>...] [--parallel] [--agents] [--json]` | B3 | built; task specs (header fields, D16 header-and-prose agreement, sections, Done-when commands), batches (shared owners, `parallel_safe`, D54), and the generated lane files (exact model ID and effort, D41); settings are the `lint` config name, with `mode: advisory` as the D59 demotion |
| `harness scoreboard [--json]` | B2 | built; sessions and usage, D19 pace, first-try pass rate, gate ERROR rate, kills, null-field flags |
| `harness selftest [group]` | B0, extended in B1 and B2 | built; rule sets, gate scripts, hooks, `harness log`, scoreboard, plus the CLI-vs-adapter cross-check. Runs from a checkout's `fixtures/`, or in an installed copy from the controls archive in the package; the result line says which |

`harness route`, `harness estimate` and `harness checkpoint` are designed and not built: each is an unknown command, exit 3.

Examples, as run in a project that uses the tool; the files they name are that project's. A first run that works from an empty folder is in [GUIDE.md](GUIDE.md) §2.

```sh
bin/harness selftest
bin/harness validate findings/*.json --rules research-lane     # one call = claim registry across lanes
bin/harness validate .harness/log/*.jsonl --rules evidence-log
bin/harness log start --orchestrator claude-code --model claude-opus-5-5 --goal "..." --usage session=0 --usage weekly=33 --usage google:weekly=15
bin/harness gate docs/tasks/001-x.md --worktree ../wt-001 --json > /tmp/g.json
bin/harness log attempt --gate-json /tmp/g.json --attempt 1 --engine claude-code-agent --outcome retry
bin/harness log end --usage session=20 --usage weekly=35 --deliverable harness/ --concurrent "none known"
bin/harness scoreboard
bin/harness registry                                           # what can run here, and the check
bin/harness registry sync                                      # after editing a committed registry layer
bin/harness config show project                                # every setting, with the layer it came from
bin/harness config check                                       # all config names, personal-layer rules included
bin/harness content check docs/                                # private terms in the tracked files under docs/
bin/harness content check --history                            # the whole checkout, and all git holds for every branch and tag
bin/harness gate docs/tasks/001-x.md --worktree ../wt-001             # from the main checkout
bin/harness lint                                               # every spec in docs/tasks/, and the lane files
bin/harness lint docs/tasks/004-a.md docs/tasks/005-b.md --parallel   # before running two tasks at once
```

Hooks are opt-in per project through `.harness/project.json` (defaults in `harnesslib/policy/project.json`; a personal `~/.config/harness/project.json` may change `notify`, raise a `mode` and hold `notes`, nothing else); the settings entry is `harness hook post-tool-use-validate` on `PostToolUse` with matcher `Write|Edit`. Modes `off`, `report`, `enforce`; the mapping is in `docs/CONTRACTS.md` §2.5. FAIL and ERROR also go to the hook's `notify` channels: `file` (`.harness/notes/hooks.jsonl`), `mac` (banner), `push` (asks the model to push to the user's devices).

Exit codes: 0 PASS, 1 FAIL, 3 ERROR (D15). A gate wrapping a tool translates the tool's codes, or its spec states a `gate.exit_map` (D43; pytest and ruff maps in `CONTRACTS.md` §2.2). The last line printed is the result line, `PASS|FAIL|ERROR <gate-name>: <text>`; with detail lines before it: at most 40 from `gate` (`--max-lines`) and `validate` (`--max-findings`, 0 for all), 200 findings from `content`, all of them from `lint`. An option a command does not understand is exit 2, from `content` exit 3.

## Layout

- `bin/harness`: entry point.
- `harnesslib/validate.py`: the rule engine. Keywords are listed in its docstring; `id`, `message` and `severity` on a schema node label its findings so a control can assert the exact reason.
- `harnesslib/result.py`: exit codes and the result-line parser (with the legacy forms).
- `harnesslib/spec.py`: reads a task spec's `harness-spec` block (only what `gate` needs).
- `harnesslib/lint.py`: `harness lint` (B3), and owner of the `lint` config name: its checks and what a personal layer may change (only tighten). Check ids in its docstring.
- `harnesslib/gate.py`: the gate runner, and owner of the `gate` config name: the environment allowlist and the output cap, and what a personal layer may change (only narrow them).
- `harnesslib/strictjson.py`: JSON as the standard defines it, no NaN or Infinity (I03, RV); the settings layers, the log's records and the gate's JSON use it; the identity file and one flag in `project.json` are still read with the standard reader.
- `harnesslib/log.py`: the evidence-log writer (`harness log`): common fields, identity file, session file, order and rule checks under a file lock.
- `harnesslib/registry.py`: the registry (`harness registry`): checks, guard fields for personal layers (D63), subagent rendering. Contract: `docs/CONTRACTS.md` §6.
- `harnesslib/config.py`: the config loader (`harness config`): the three layers, the merge with each value's layer, the ownership rule, and leaving out a personal layer that breaks a rule. Contract: `docs/CONTRACTS.md` §7.
- `harnesslib/project.py`: owner of `project.json`: its checks and what a personal layer may change.
- `harnesslib/content.py`: `harness content` and owner of the `content` config name (D96 (D8)): how a term matches, what is read, and the rule that a term is never printed.
- `harnesslib/policy/`: the harness layer of each config name (`content.json`, `gate.json`, `registry.json`, `project.json`, `lint.json`); `policy/lane-prompt.md`: the default lane prompt.
- `harnesslib/scoreboard.py`: reads every log; definitions in its docstring and D36.
- `harnesslib/hook.py`: the hook adapter (`adapt`, verdict to hook output) and the hooks built on it.
- `harnesslib/selftest.py`: runs every case in `fixtures/<group>/`: `positive[-slug]/` must PASS, `negative-<slug>/` must FAIL and `error-<slug>/` must ERROR, with `expect.json`'s `reason_contains` in the output where it gives one (all but twelve do). Group kinds (`validate-*`, `hook-*`, `module` for in-memory checks, gate scripts) are described in its docstring.
- `harnesslib/rules/*.json`: rule sets. Adding a family's record format is a new file here plus its fixtures; no engine change.
- `scripts/ci/secret-scan.sh`: the secret scan CI runs on every push, over the whole history, what a merge commit itself adds included, with a pinned gitleaks (`secret-scan.json`); a shallow clone or a repository with no commit is an ERROR. Its controls are `secret-scan-controls.sh`. `scripts/git-hooks/pre-commit` scans staged changes with whatever gitleaks is installed, whose version it does not check (enable once per clone: `git config core.hooksPath scripts/git-hooks`); git does not run it for a merge commit it makes by itself.
- `fixtures/`: controls. A rule set is not built until `harness selftest` passes them.
- `harnesslib/controls.py`: the controls as one archive (`harnesslib/controls.zip`), so that an installed copy can run them: packing, the checks on unpacking, and a comparison of two folders. Its docstring gives the format. `setup.py` packs the archive when the package is built; it is not kept in the repository.
- `proofs/`: checks that are run by hand and in CI, not by the selftest: `installed-copy.py` (an installed copy runs the same controls as the checkout, with the same verdicts, and the builds that must stop do) and `controls-archive-mutations.py` (57 ways to break `controls.py`, each of which turns the expected controls red). Two more are run by hand: `content-gate-gaps-mutations.py` and `scoreboard-log-registry-mutations.py`, which put faults that were fixed back one at a time.
