<!-- The outside review of the contract, the guide and the secret scan, word for word. Reviewer: GPT-6.3 Astra (Codex, high effort, ChatGPT Plus plan), 2026-12-23, 16:40 to 16:47 and, after the plan's limit had reset, 17:59 to 18:05 PST. It read the branch as it stood at commit ea5e1d7, in a copy without history. Its scripts are in 2026-12-23-contract-and-guide_probes/. What was checked: 2026-12-23-contract-and-guide_verification.md. -->

# Outside review — contract, guide and secret scan

**Block the merge.** The scan misses a finding introduced by a merge commit. The guide promises isolation between people's usage and spending that the scoreboard does not provide. The registry also overwrites a hand-written file in a case the contract explicitly says it protects.

The existing controls are green. They do not cover these failures.

## Verification

| Command | Actual result |
|---|---|
| `python3 src/bin/harness selftest` | `PASS selftest: 518 control(s), each with its verdict and exact reason; hook adapter agreed with the CLI on 78, slowest hook process 108 ms` |
| `gitleaks version` | `8.30.1` |
| `src/scripts/ci/secret-scan-controls.sh` | `PASS secret-scan-controls: 7 control(s), each with its exit code and reason` |

Python 3.13.7, macOS. The selftest required permission to bind its own loopback mock server. No external network was used.

I left the reproductions and captured outputs under `scratch/`. Each command below is runnable from the review directory with the environment specified in the request. The Python probes create fresh repositories, print the harness commands they execute, and show their exit codes. I quote the relevant output below, abbreviating temporary paths. File references are relative to `src/`.

## P1 — Merge blockers

### 1. The full-history secret scan misses changes introduced by merges

**`scripts/ci/secret-scan.sh:64-71`, `.github/workflows/secret-scan.yml:25-32`, `README.md:53`, `docs/COMMANDS.md:65`**

I created two branches, merged them, and added a synthetic finding during the merge itself. The pre-commit hook detected it. The CI scan passed the resulting history.

Run `bash scratch/scan.sh`.

```text
1 Finding:     aws_access_key_id = REDACTED
4
0 PASS secret-scan: no leaks in 4 commit(s), full history (gitleaks 8.30.1)
```

The captured Git trace explains the result.

```text
git log -p -U0 --full-history --all --diff-filter=tuxdb
```

The same installed scanner, with merge diffs enabled, detected the finding.

```sh
gitleaks git --log-opts="--all --full-history --diff-merges=first-parent" \
  --no-banner --redact --exit-code 10 --report-format json --report-path ../out.json .
```

```text
10 ... 4 commits scanned.
[('cloud.ini', 'aws-access-token')]
```

The wrapper's commit count comes from a separate `git rev-list`. It cannot establish which changes gitleaks examined.

**Smallest fix:** Explicitly enable merge diffs in the scan invocation, retain the full-history and all-ref options, and add a merge-only finding to the controls.

### 2. The scoreboard mixes different people's plans and balances

**`docs/GUIDE.md:148`, `docs/CONTRACTS.md:158-167`, `harnesslib/scoreboard.py:103-114,166-178,291-307`**

The guide promises that nothing of another person's plans or spend reaches a session. The scoreboard reads all project logs. Usage is grouped by provider and window, without actor or plan. Balance readings are grouped by provider.

Run `python3 scratch/edge.py users`.

Pavo recorded 10% usage and a $25 balance. Wren subsequently recorded 94% on a different plan and a $1 balance.

```text
face1234 ... closed ... Pavo@moss
abcdef12 ... open ... Wren@moss
openai:session: 94% read ... at or over 75%: no new fan-out
openrouter:balance: $1 read ... at or below the $2 reserve: no new metered call
PASS scoreboard: 2 session(s), 1 open (abcdef12), 0 attempt(s), 0 null-field flag(s)
```

The personal registry does not isolate the evidence.

**Smallest fix:** Remove the isolation promise immediately. Scope pacing, balances and overrides to an explicitly identified account or actor before recommending shared project logs for independent subscriptions.

### 3. A later session can erase earlier spending from a provider's balance calculation

**`docs/CONTRACTS.md:177,248`, `docs/GUIDE.md:135,140`, `harnesslib/scoreboard.py:273-288,307-329`**

Balance attribution looks up a task by task ID alone. A later session's task record can therefore change which provider receives an earlier attempt's spend.

Run `python3 scratch/last.py guards`.

The first session recorded $3 of metered spending against a $4 balance, with a $2 reserve.

```text
aqua:balance: $4 read ... own reported spend since $3, so at most $1
... at or below the $2 reserve: no new metered call
```

The second session logged the same task routed to another provider. No new spending or balance reading occurred.

```text
aqua:balance: $4 read ... own reported spend since $0, so at most $4
... reserve $2: above it
PASS scoreboard: 2 session(s), 0 open, 1 attempt(s), 0 null-field flag(s)
```

This reverses a spending stop.

**Smallest fix:** Key the task lookup by `(task_id, session_id)`, as first-try attribution already does. Prefer recording the resolved provider directly in each metered attempt.

### 4. Registry sync can overwrite a hand-written file

**`docs/CONTRACTS.md:251`, `harnesslib/registry.py:535-561,638-663`**

The contract says files without the generated marker are never touched. `read_text()` treats every `OSError` as absence. A hand-written file which is writable but unreadable is consequently overwritten.

Run `python3 scratch/edge.py sync`.

The same hand-written file, readable first and then write-only, produced these results.

```text
1 FAIL registry: 1 hand-written file(s) in .claude/agents block sync ...
0 PASS registry: 4 lane file(s) in .claude/agents, 4 written, 0 removed, 6 warning(s)
['---', '# Generated by `harness registry sync` from the harness registry, lane sonnet-high; edit the registry, not this file.']
```

The original contents were lost.

**Smallest fix:** Treat only `FileNotFoundError` as absence. Return ERROR on all other read failures before writing anything.

## Contract §1 — Work orders

| Severity and location | Confirmed discrepancy and reproduction | Smallest fix |
|---|---|---|
| **P2** `CONTRACTS.md:44,60-65`, `lint.py:269-275,332-335,360-362` | Required fields can be explicitly null. `python3 scratch/check.py lint` with `owns:null` and separately `gate:null` gives `0 PASS lint: 1 spec(s), 0 warning(s)` in both cases. Gate then gives `3 ERROR gate: ... owns must be a list of paths` or `... has no 'gate' object`. `spec_version:true` also passes. | Reject null required values and require an integer version, excluding booleans. |
| **P2** `CONTRACTS.md:43,63-64`, `GUIDE.md:73`, `lint.py:272-273,321-330` | Unknown-key checking covers only the top level. `python3 scratch/check.py lint` accepts `budget.max_atempts` and `gate.exit_mpa` with `0 PASS lint: 1 spec(s), 0 warning(s)`. An assignee missing `model` also passes. `python3 scratch/last.py syntax` confirms duplicate `status` keys pass, while `gaet` fails `[unknown-field]`. | Say explicitly that nested and duplicate keys are unchecked, or validate them. Document that `assignee.model` may be absent or null. |
| **P2** `CONTRACTS.md:44-45,67,71`, `lint.py:164-171,343-348,508-520` | Ownership is compared as literal strings. `python3 scratch/check.py lint` accepts ownership of `docs/./tasks/`. Two parallel orders owning `pond/reed` and `pond/./reed` produce `0 PASS lint: 2 spec(s), 0 lane file(s), 0 warning(s)`. The identical spelling correctly fails `[shared-owner]`. | Reject noncanonical path components or normalize before every ownership comparison. |
| **P2** `CONTRACTS.md:54-60,68-70`, `GUIDE.md:73`, `README.md:15`, `lint.py:151-161,179-189,472-481` | A Done-when section can be empty, contain `* no command`, or contain a backticked noun. All give `0 PASS lint: 1 spec(s), 0 warning(s)` in `python3 scratch/check.py lint`. A prose Branch with no header branch passes too. Only top-level `- ` bullets are inspected. | Describe the exact Markdown syntax and the limited backtick check. Require at least one recognized check if completeness is promised. |
| **P2** `CONTRACTS.md:15,54-56`, `spec.py:27-31`, `lint.py:151-160` | `python3 scratch/last.py syntax` gives `missing-section x9` for `###` headings, `no-header x1` for tilde fences and for a space between the backticks and `harness-spec`. Duplicate required headings fail `[section-order]`. | Specify literal triple-backtick header syntax and unique `## ` headings. |
| **P2** `CONTRACTS.md:37-52,63`, `lint.py:288-315,343-345,397-435` | Several constraints are missing from the field table. Run `python3 scratch/check.py lint`. Output includes `bad-branch x1, bad-budget x3, bad-checkpoint x1, bad-forbids x1, bad-owns x1, bad-parallel-safe x1, bad-routing x1`. Branch must be nonempty, ownership paths repo-relative with forward slashes, `parallel_safe` boolean, attempts integer 1–8, token and dollar budgets positive numbers or null, checkpoint interval positive integer or null. Empty routing fails, but routing with only an invented model passes. | Add those types and limits. Specify the actual routing checks and distinguish alias rejection from registry membership. |
| **P2** `CONTRACTS.md:71-72`, `lint.py:508-529` | `python3 scratch/check.py lint` with a closed and a merged spec sharing a file gives ordinary lint `0 PASS ... 0 warning(s)`, then parallel lint `1 FAIL ... shared-owner x1`. Parallel checks apply to every supplied spec. With `shared-owner: off`, ordinary lint still emits its hardcoded warning. | Document the live-spec distinction and make severity settings consistent. |

The family, status, agent and tier enumerations, eight required top-level names, default section order, pointer phrases and advisory mode match the policy and controls.

## Contract §2 — Gates and hooks

### P2 — A PASS receipt is less strictly checked than described

**`docs/CONTRACTS.md:123-132`, `docs/GUIDE.md:103`, `harnesslib/gate.py:263-303`**

Run `python3 scratch/check.py gates`.

A gate printed a FAIL line, then `PASS pond: OK`, then additional output, and exited zero.

```text
0 FAIL pond: frost
reeds
harness: output continued after the result line; it should be the last line
PASS pond: OK
```

The runner accepts `OK` as the entire PASS explanation, multiple result lines and trailing output. It chooses the last parseable result on the preferred stream. A zero exit without any PASS line correctly returns ERROR.

**Smallest fix:** Separate the gate author's obligations from runner enforcement. If these are intended as mandatory receipt checks, reject duplicate result lines, a meaningless receipt and trailing output.

### P2 — The evidence record loses the raw gate exit

**`docs/CONTRACTS.md:112,132,164`, `docs/GUIDE.md:76`, `harnesslib/gate.py:205-211`, `harnesslib/log.py:534-542`**

Run `python3 scratch/last.py exits`.

A mapped exit 4 produces the following gate JSON.

```text
"verdict": "FAIL", "exit_code": 1, "gate_exit": 4
```

After `log attempt`, the stored group is:

```text
{'verdict': 'FAIL', 'reason': 'frost', 'duration_ms': 1807,
 'name': 'pond', 'signature': 'b7cddffddf9b5395'}
```

`gate_exit`, `exit_code`, `legacy` and `retry_input` disappear. The signature is recomputed. A supplied JSON object containing only a task ID and PASS verdict also produced `0 PASS log: appended attempt`, with null reason and duration.

**Smallest fix:** Describe the gate JSON and stored group separately. Preserve the raw exit if it is part of the evidence contract. State that the writer does not authenticate or fully validate a gate receipt.

### P2 — The invocation and environment guarantees need qualification

**`docs/CONTRACTS.md:90-101`, `docs/GUIDE.md:76,106`, `harnesslib/spec.py:42-60`, `harnesslib/gate.py:140-146,317-351`**

Run `python3 scratch/last.py exits` and `python3 scratch/check.py gates`.

```text
gate with only header.id and gate, no owns or version
0 PASS pond: 1 sample
cwd main, spec in lane, gate path from lane
1 harness: gate exited 4; the spec's exit_map makes it FAIL (D43)
...
0 PASS pond: saffron
```

The runner does not lint the whole order or verify which checkout is the main one. It checks the supplied directory against the resolved spec and executable. The `saffron` value came from an environment variable allowed by project configuration alone, without `gate.env`.

**Smallest fix:** Document the actual checks, the current-directory default and the need for separate lint. State that either the project allowlist or the spec can pass a variable. Retain README's useful warning about interpreter-plus-script gates.

### P3 — Exit codes and output limits are described too broadly

**`docs/CONTRACTS.md:103-119`, `docs/COMMANDS.md:44`, `harnesslib/gate.py:285-303,401-409`**

Run `python3 scratch/check.py gates`, `python3 scratch/last.py syntax`, and `python3 scratch/edge.py metadata`.

```text
harness: gate exited 2; recorded as FAIL
harness: gate exited 1; the spec's exit_map makes it ERROR
harness: gate exited 3; the spec's exit_map makes it FAIL
2 harness gate: error: unrecognized arguments: --max-findings 0
2 harness lint: error: unrecognized arguments: --max-findings
[51, 'FAIL lint: ... 50 error(s) ... done-when-no-command x50']
```

Maps override even raw 1 and 3. Argument errors can exit 2. `--max-findings` belongs to validate, gate uses `--max-lines`, lint prints all findings, and content lists up to 200.

**Smallest fix:** Scope the exit table to verdicts and explain map precedence. Put the output flags alongside their respective commands.

### P2 — Turning on the hook requires an output mapping

**`docs/GUIDE.md:39,75,163`, `docs/COMMANDS.md:42`, `harnesslib/hook.py:181-202`, `harnesslib/policy/project.json:5`**

Run `python3 scratch/more.py config`.

With enforce mode and no output mapping, an invalid JSON file returns exit 0 silently. After adding a matching `*.json` research-lane mapping:

```text
2 pond.json: parse: $: invalid JSON: Expecting value ...
FAIL validate-research-lane: 1 error(s) in 1 of 1 file(s): parse x1
```

The shipped output list is empty. The hook needs external registration too. The suggested `$CLAUDE_PROJECT_DIR/bin/harness` path assumes the consuming project contains the tool.

**Smallest fix:** Supply one complete registration and project-config example, including `outputs`, with the installed-command alternative.

The documented 1 MiB per-stream cap, 4096-byte minimum, shipped allowlist, timeout behavior, legacy forms, and ordinary hook verdict mapping agree with the implementation and controls.

## Contract §3 — Evidence log

### P2 — The order's attempt budget does not govern logging

**`docs/CONTRACTS.md:51,109,194`, `docs/GUIDE.md:91,100,107`, `harnesslib/log.py:484-486,493-557`**

Run `python3 scratch/check.py logs`.

The work order sets `max_attempts: 1`. The same failure was logged repeatedly.

```text
--attempt 1   0 PASS log: appended attempt ... (record 3)
--attempt 2   0 PASS log: appended attempt ... (record 4)
--attempt 3   1 FAIL log: nothing written: kill-rule-due: same_error_3 ...
--attempt 1   0 PASS log: appended attempt ... (record 5)
--attempt 8   1 FAIL log: nothing written: kill-rule-due: max_attempts (attempt 8 of 8)
```

The writer uses a fixed ceiling of eight and caller-supplied numbering. It does not read the order's budget. Reusing an attempt number is allowed. Cycles include ABCABC as well as ABAB.

`python3 scratch/last.py timing` also shows that ERROR can be recorded as an attempt.

```text
gates: 2 attempt(s), PASS 0, FAIL 1, ERROR 1, ERROR rate 0.5
```

ERROR is excluded from first-try judgment and repeated-failure counting. The caller must manage the retry number.

**Smallest fix:** Describe the order budget as orchestrator policy until the writer reads it. Document numbering, both cycle lengths and `--coached`.

### P2 — Generic append bypasses several supposedly enforced rules

**`docs/CONTRACTS.md:164-166,177-182,190,194`, `harnesslib/log.py:612-616`, `harnesslib/rules/evidence-log.json:35-45,76-90,130-143,172-198`**

Run `python3 scratch/check.py logs`.

All of the following were accepted:

- Empty `usage_reading` with no keys, balances or usage entries.
- A manually supplied key reading with negative `limit_remaining_usd`.
- An override for an unknown provider and window, expiring in 2030.
- An attempt numbered eight with `kill_rule: max_attempts`, outcome retry and coaching false.
- `--cost-basis plan --spend-usd 1`.

```text
0 PASS log: appended usage_reading ... (record 7)
0 PASS log: appended usage_reading ... (record 8)
0 PASS log: appended override ... (record 9)
1 FAIL log: nothing written: no-window: no provider 'aqua' in the registry
0 PASS log: appended attempt ... (record 10)
0 PASS validate-evidence-log: 1 file(s), 10 record(s), 0 errors, 0 warning(s)
```

The failure above is from the dedicated `log override` command for the same nonexistent provider.

`python3 scratch/edge.py pools` confirms the same distinction for an ambiguous metered model.

```text
3 ERROR log: nothing written: model frost is on more than one provider ...
0 PASS log: appended attempt ... (record 2)
```

**Smallest fix:** Move mandatory cross-field rules into shared validation or restrict generic append for those record types. Until then, list separately what the schema, dedicated builders and generic append enforce.

### P2 — Session order is checked against a filename prefix

**`docs/CONTRACTS.md:158,164`, `harnesslib/log.py:203-211,619-628`, `harnesslib/rules/evidence-log.json:6-9`**

Run `python3 scratch/last.py timing`.

After starting `face1234`, readings for `face1234-dawn` and `face1234-dusk` were accepted into the same file without starting either session.

```text
0 PASS validate-evidence-log: 1 file(s), 4 record(s), 0 errors, 0 warning(s)
...
NO session_start
NO session_start
PASS scoreboard: 3 session(s), 2 open (face1234, face1234), 2 attempt(s), 0 null-field flag(s)
```

**Smallest fix:** Compare the complete session ID with the existing log's records before accepting an append. Refuse prefix collisions explicitly.

### P2 — A damaged log can still accept records

**`docs/CONTRACTS.md:3,164`, `harnesslib/log.py:678-683,707-727`**

Run `python3 scratch/check.py logs`.

After inserting `{}` as an existing line:

```text
0 PASS log: appended usage_reading ... (record 13)
1 FAIL validate-evidence-log: 9 error(s) in 1 of 1 file(s): required x7, filename x2
```

The damage check rejects invalid UTF-8, JSON and non-object lines. It does not revalidate existing objects against the schema.

**Smallest fix:** Narrow the promise to syntactically damaged lines or validate existing records under the lock.

### P2 — Important record constraints and gaps are missing

**`docs/CONTRACTS.md:169-196`, `harnesslib/rules/evidence-log.json:145-218`, `harnesslib/validate.py:43-45`**

Run `python3 scratch/edge.py records`.

```text
FAIL log: ... bad-ts x1, min_items x1, min_length x1, minimum x1, negative-number x1
FAIL log: ... bad-hash x1
FAIL log: ... bad-signature x1, minimum x1
PASS validate-evidence-log: 1 file(s), 4 record(s), 0 errors, 0 warning(s)
```

The omitted rules include:

- Estimate task IDs must be a nonempty array, agents at least one, and basis nonblank text.
- Timestamps require the accepted extended form. `2026-12-23T14:00+0000` fails, despite being an ISO offset form.
- Decision hashes require exactly 64 lowercase hexadecimal characters. Gate signatures require 16 lowercase hexadecimal characters.
- `same_error_count` must be at least one when present and non-null.

Conversely, negative `fallbacks_used`, negative review corrections, null reviewer fields, and wrongly typed routing model and effort values passed. Several fields are presence checks only.

**Smallest fix:** Add the actual types, minima and nullability to the contract, and label the presence-only fields.

### P3 — Rolling resets and override limits are misstated

**`docs/CONTRACTS.md:165-166`, `docs/GUIDE.md:134-136`, `harnesslib/log.py:293-301,448-465`**

Run `python3 scratch/edge.py errors`.

```text
0 PASS log: appended usage_reading ... (record 2)
1 FAIL log: ... reset-unknown ...
1 FAIL log: ... override-too-long ... 2026-12-30T14:00+00:00 ...
3 ERROR log: ... reset is 6.0 h away ... window rolls over 5 h ...
```

A rolling usage reading without a reset is accepted. With an unknown fixed reset, overrides are still capped at one day or seven days. An excessive rolling reading reset is ERROR, while an excessive override is FAIL.

**Smallest fix:** Specify these distinctions and say that seven days is the configurable balance-age default. `python3 scratch/edge.py users` confirmed an eight-day-old reading remained usable with `max_age_days:14`.

## Contract §4 — Checkpoint

**P3 — `docs/CONTRACTS.md:204-217`.** The proposed check says five sections. Its template has four level-two sections.

Run `python3 scratch/edge.py metadata`.

```text
checkpoint ['## Done', '## Partial output', '## Next', '## Blockers']
```

`harness checkpoint` exits 3 and is correctly marked unbuilt.

**Smallest fix:** Say four sections plus the heading and metadata, or add the missing section.

## Contract §5 — Research records

### P2 — The documented field list is insufficient to produce a valid file

**`docs/CONTRACTS.md:221-226`, `harnesslib/rules/research-lane.json:5,11-19,42-75`**

Run `python3 scratch/more.py research`.

```text
1 lane.json: parse: $: expected a JSON array, got object
FAIL validate-research-lane: 15 error(s) ... required x14, unknown-key x1
FAIL validate-research-lane: 3 error(s) ... required x3
```

The file must be a JSON array. `facts` must contain `status`, `license`, `geometry` and `scale`, with the required nested state and borrowability fields. Scores must contain exactly these ten criteria:

`terrain`, `hydrology`, `climate`, `gis`, `human`, `integrability`, `game_map`, `worldbuilding_ai`, `output_quality`, `community`.

Each needs `score`, `confidence`, `evidence` and `source_urls`, including when the score is null. Confidence is high, medium, low or null.

**Smallest fix:** Add a minimal valid record and link the enumerations directly to the shipped rule file.

### P2 — Web and local citations are checked less strictly than claimed

**`docs/CONTRACTS.md:225-226`, `harnesslib/validate.py:181-182,229-275`, `harnesslib/repo.py:55-68`**

Run `python3 scratch/more.py research`.

| Input | Actual result |
|---|---|
| Non-null score citing `httpbogus` | `0 PASS ... 0 errors, 0 warning(s)` |
| Missing `/missing/reed` or `file:///missing/reed` | `0 PASS ... 1 warning(s)` |
| Missing absolute citation with `--shared` | `1 FAIL ... absolute-path x1` |
| Tracked binary artifact without a URL | `0 PASS ... 1 warning(s)` |
| Tracked artifact deleted from disk before validation | `0 PASS ... 0 errors, 0 warning(s)` |
| Bare root filename `reed.md` | `1 FAIL ... bad-source x1, not-in-repo x1` |
| Unknown cited commit | `3 ERROR ... commit-unknown` |

The score URL validator checks only the `http` prefix. Absolute paths return early, and unavailable artifact contents can skip the source-URL test. Unpinned tracked citations are read from disk.

**Smallest fix:** Document the exceptions, root filename syntax (`./reed.md`), and FAIL versus ERROR cases locally. Tighten URL parsing and report unavailable artifact content.

### P2 — The cross-lane claim registry misses duplicate IDs

**`docs/CONTRACTS.md:223`, `docs/COMMANDS.md:24`, `harnesslib/validate.py:293,387-394`**

Run `python3 scratch/more.py research`.

```text
harness validate --rules research-lane a/lane.json b/lane.json
0 PASS validate-research-lane: 2 file(s), 2 record(s), 0 errors, 0 warning(s)

harness validate --rules research-lane a/lane.json b/moss.json
1 ... duplicate-id: $.id: "moss" already used at lane.json[0]
```

Only the second filename changed. The validator identifies a location by basename and array index, so two different files can appear to be the same occurrence.

**Smallest fix:** Use the full input path and record index for duplicate tracking.

## Contract §6 — Registry

| Severity and location | Confirmed discrepancy and reproduction | Smallest fix |
|---|---|---|
| **P2** `CONTRACTS.md:238,246`, `registry.py:312-316` | The personal OpenAI example omits `at_limit`. `python3 scratch/more.py registry` with the placeholders filled gives `1 FAIL config: registry 1 error(s): limit-unstated x1`. Adding `"at_limit":"stop"` gives `0 PASS config: registry ok`. GUIDE's example includes it correctly. | Fix the contract example. |
| **P2** `CONTRACTS.md:248-251`, `registry.py:233-240,491-504` | The runnable definition says “not retired,” contradicting the unverified rule immediately above. `python3 scratch/more.py registry` shows `model claude-sonnet-5-5 is unverified ... mark it active first`. A person-only model assigned to lanes produces `person-only-model x2`. | Require active status in the runnable definition, and explicitly forbid person-only lane models. |
| **P2** `CONTRACTS.md:246-249`, `registry.py:67-69,163-208,299-305,333-377` | `python3 scratch/more.py registry` gives `bad-effort x1, bad-key x2, bad-pace x5, bad-reset x1, bad-shape x1`. Missing constraints include rolling hours `(0,168]`, percentages 0–100, key timeout `(0,120]`, nonnegative expiry warning and reserve, positive maximum age, lowercase weekday names, nonempty engine provider lists, and efforts limited to `low, medium, high, xhigh, max`. The boundary values 168 and 120 pass. | Add the bounds and allowed values to the table. |
| **P3** `CONTRACTS.md:230,248`, `registry.py:155,469` | `python3 scratch/more.py registry` accepts boolean `registry_version:true` and compact `price_checked:"20261221"` with `0 PASS config: registry ok`. | Enforce integer version and the stated date spelling, or describe the accepted forms. |
| **P2** `CONTRACTS.md:251`, `GUIDE.md:129`, `registry.py:595-605` | With malformed personal JSON, `python3 scratch/more.py registry` gives `3 ERROR registry: personal registry.json ... is not valid JSON` for `registry sync --check`. Repairing the personal file gives `0 PASS registry: .claude/agents matches the registry`. Generated contents use committed layers, but a personal parse error still prevents sync. | Load only committed layers for sync, or state the prerequisite. |
| **P2** `CONTRACTS.md:251`, `registry.py:535-561,638` | `python3 scratch/edge.py sync` produces `1 PermissionError: [Errno 13] Permission denied ... .claude/agents` for an unreadable directory. `python3 scratch/more.py registry` produces `1 UnicodeDecodeError: ... byte 0xff ...` for an invalid UTF-8 file. Both escape the promised ERROR handling. | Catch planning, listing and decoding failures, returning exit 3 before writes. |

The shipped registry enables no providers. Native sync renders four lane files even when availability conditions differ, consistent with the documented separation of rendering and availability.

## Contract §7 — Settings

The order is correct: harness → project → personal. Object merging, null deletion, list replacement, and project hook opt-in match the loader. `python3 scratch/more.py config` confirmed project mode, personal notification provenance and refusal of a personal mode reduction.

### P2 — Personal-layer fallback is command-dependent

**`docs/CONTRACTS.md:269`, `docs/GUIDE.md:127`, `harnesslib/lint.py:617-620`, `harnesslib/registry.py:122-127,595-601`, `harnesslib/gate.py:128-137`**

Run `python3 scratch/more.py config`.

With malformed personal settings for the respective names:

```text
0 PASS pond: 1 reed
3 ERROR lint: personal lint.json ... is not valid JSON
3 ERROR registry: personal registry.json ... is not valid JSON
```

Gate falls back. Lint and registry stop. Content also stops on an unreadable personal list.

**Smallest fix:** Replace the universal fallback statement with a per-command table.

### P2 — A committed link does not always make the consuming command exit 3

**`docs/CONTRACTS.md:265`, `harnesslib/log.py:219-226`, `harnesslib/scoreboard.py:63-72`, `harnesslib/hook.py:210-233`**

Run `python3 scratch/more.py config` and `python3 scratch/last.py guards`.

```text
3 ERROR registry: ... [layer-link]
0 ... registry unavailable (... [layer-link]); no pace lines
PASS scoreboard: 1 session(s) ...
0 {"systemMessage": "ERROR hook-post-tool-use-validate: ... is a link ..."}
```

More seriously, the identical ambiguous metered attempt was rejected with a readable registry and accepted after replacing it with a symlink.

```text
3 ERROR log: nothing written: model frost is on more than one provider ...
0 PASS log: appended attempt ... (record 3)
```

The log writer substitutes an empty registry on load error, which loses the information needed to detect ambiguity.

**Smallest fix:** Preserve the documented hook fail-open behavior as an explicit exception. Propagate registry errors where metered attribution requires registry data. Document the scoreboard's degraded mode.

### P3 — Personal edits and config output have exceptions

**`docs/CONTRACTS.md:72,97,271,275`, `docs/COMMANDS.md:42`, `README.md:19`, `harnesslib/config.py:355-358,374-386`**

Run `python3 scratch/more.py config` and `python3 scratch/last.py paths`.

Personal `notes` are accepted for project, lint and gate.

```text
0 ['"personal": "applied"', '"notes": "lilypad"']
```

Human-readable config output omits top-level notes. Content settings deliberately redact terms.

```text
terms = <1 value(s), not shown>  [personal]
```

**Smallest fix:** Include personal notes among permitted edits, and qualify “every value” with the omitted and redacted fields.

## Contract §8 — Content gate

### P2 — Ranged history can miss a full path

**`docs/CONTRACTS.md:304`, `harnesslib/content.py:485-499,526-533,568-573`**

Run `python3 scratch/more.py content`.

The probe renamed an unchanged folder to `reed`, then renamed it away. The private term was `reed/leaf`. Git confirmed that the intermediate commit held that path.

```text
bud.txt
reed/leaf
still
```

```text
harness content check --history --range=HEAD~2..HEAD
0 PASS content: 2 file(s), 1 excluded, 2 commit(s), 1 term(s), 0 hits

harness content check --history
1 error history path <term 1> (tree 09210b3d66): term 1 [private-term-history]
```

The range's object enumeration excludes an unchanged subtree that existed before the range. The subsequent path walk cannot reconstruct the renamed path.

**Smallest fix:** Traverse the complete trees of selected commits, fetching necessary subtree objects locally even when the revision range omitted them. Add this rename case to the controls.

### P2 — Exclusions and path arguments do not limit history

**`docs/CONTRACTS.md:289,298-304`, `README.md:20`, `harnesslib/content.py:371-377,636-640`**

Run `python3 scratch/more.py content`.

```text
harness content check
0 PASS content: 1 file(s), 1 excluded, 1 term(s), 0 hits

harness content check --history
1 error history bud.txt (blob 660cd2e452):1: term 1 [private-term-history]

harness content check still --history --range=--branches
1 error history bud.txt (blob 660cd2e452):1: term 1 [private-term-history]
```

`bud.txt` was excluded and outside the selected path. History still read it. All ref names are also checked even when the selected commit range excludes their targets.

**Smallest fix:** State that path arguments and exclusions apply to the current tree only, and that ref-name checking is independent of the selected history range.

### P3 — Range options, unknown keys, JSON errors and line endings have exceptions

**`docs/CONTRACTS.md:290-293,298,304-306`, `harnesslib/content.py:163-175,405-411,502-508,618-630`**

Run `python3 scratch/more.py content` and `python3 scratch/last.py syntax`.

- `--range=--branches` is accepted. The implementation also allows `--tags` and `--remotes`, alongside `--all`. The contract says every other option is refused.
- A committed `_terms` key gives `0 PASS config: content ok`. Underscore-prefixed unknown keys are exempt. Empty committed `terms` also passes.
- A duplicate-key load error returns JSON with `verdict` and `result`, without `findings`. Committed terms produce `"hits":[]`, also without `findings`.
- CRLF staged versus LF on disk produces two reports for the same line.

```text
error bud.txt:1: term 1 [private-term]
error bud.txt (staged):1: term 1 [private-term]
```

**Smallest fix:** List the four permitted ref-set options, document the distinct JSON error shapes, reject unknown private-looking keys, and normalize line endings symmetrically.

The ordinary content matching, term masking and 200-finding limit worked. A 220-hit example printed 200 findings and a count of 20 omitted. JSON returned all 220.

## Newcomer walkthrough and cross-document contradictions

### P2 — First command failure is `log start`

**`docs/GUIDE.md:53-56,73-83,163-165`, `docs/COMMANDS.md:26`, `docs/CONTRACTS.md:164-165`**

Run `python3 scratch/check.py guide`.

I initialized a fresh repository. Before and after creating `.harness/project.json` containing `{}`, the first lint returned:

```text
0 PASS lint: 0 spec(s), 0 lane file(s), 0 warning(s)
```

That is the first misleading success. No example work order is provided in the project.

The first failed command was the COMMANDS start example, using a made-up goal.

```sh
harness log start --model claude-opus-5-5 --goal "Map reeds" \
  --usage session=0 --usage weekly=33 --usage google:weekly=15
```

After resolving each prerequisite, the successive errors were:

```text
3 ERROR log: nothing written: no identity file at .../identity.json ...
3 ERROR log: nothing written: no session id: pass --session-id ...
3 ERROR log: nothing written: session id 'fern0001' must start with 8 lowercase hex characters
3 ERROR log: nothing written: pass --orchestrator ...
3 ERROR log: nothing written: --usage 'session=0': no plan name for provider anthropic ...
```

The actor must contain only ASCII letters, digits and hyphens. Start and end require `--usage`. End also requires `--concurrent`. Missing command-line options produce exit 2.

With identity and session ID supplied, this worked:

```sh
harness log start --orchestrator human --model finch \
  --goal "Map reeds" --usage aqua/sprig:weekly=10
```

```text
0 PASS log: appended session_start ... (record 1)
```

I then successfully completed lint, task append, gate, attempt, review append, end and scoreboard in the fresh repository.

```text
finch low | paint: 1/1 = 100%
PASS scoreboard: 1 session(s), 0 open, 1 attempt(s), 0 null-field flag(s)
```

**Smallest fix:** Put opt-in, identity, session ID format, orchestrator selection and usage-plan setup before the first workflow diagram. Ship one complete runnable example with a spec, gate, task JSON and review JSON.

### P2 — Gate and log commands cannot simply be run from the lane

**`docs/GUIDE.md:146`, `docs/COMMANDS.md:27-29,37`, `harnesslib/gate.py:317-325`, `harnesslib/log.py:173-193`**

Run `python3 scratch/check.py guide`.

```text
harness gate docs/tasks/001-moss.md
3 ERROR pond: the spec is inside the worktree ...

harness log start --root ../lane ...
3 ERROR log: nothing written: ... is a linked worktree ...

harness gate docs/tasks/001-moss.md --worktree ../lane --json
0 ... "verdict": "PASS" ...
```

The guide says any agent can run these commands as Done-when lines. Their locations and arguments matter.

**Smallest fix:** Label the main-checkout commands, explain `--worktree` and `--root`, and show how the separate worktree is created.

### P2 — The guide promises PR checks that this repository does not run

**`docs/GUIDE.md:65,78,146`, `.github/workflows/ci.yml:6-8,32-33`, `.github/workflows/secret-scan.yml:7-9`**

Run `python3 scratch/edge.py metadata`.

```text
secret-scan.yml ['push:', 'workflow_dispatch:', 'cancel-in-progress: true', 'fetch-depth: 0']
ci.yml ['push:', 'workflow_dispatch:', 'cancel-in-progress: true',
        'run: python bin/harness selftest', 'run: python bin/harness selftest']
```

Neither workflow declares `pull_request`. Neither reruns a work order's gate. The CI workflow runs selftests and installation checks.

**Smallest fix:** Identify PR gate execution as something the consuming repository must configure. Describe the shipped workflows separately.

### P2 — The log commit and ignore instructions conflict

**`docs/GUIDE.md:67,79,87`, `docs/CONTRACTS.md:161-162`**

Run `python3 scratch/last.py paths`.

After a successful start and end:

```text
?? .harness/log/2026-12-23_Pavo_face1234.jsonl
?? .harness/project.json
```

After following the guide's `.git/info/exclude` instruction for `.harness/`:

```text
.harness/project.json
.harness/log/2026-12-23_Pavo_face1234.jsonl
status with exclude ''
```

`log end` does not commit anything. Excluding the entire directory also hides newly created settings and evidence that the normal workflow says to commit. Ignoring logs during ownership checks is a gate-author responsibility.

**Smallest fix:** Separate local-only use in someone else's repository from the committed workflow. Give the explicit Git commit step and its timing relative to merge.

### P2 — Command reference has stale and missing entries

**`docs/COMMANDS.md:3,9-18,23-39,44,63`, `README.md:23`**

Run `python3 scratch/edge.py metadata`, `python3 scratch/last.py paths`, and `python3 scratch/check.py guide`.

```text
usage: harness log [-h] {start,end,reading,override,attempt,append} ...
usage: harness gate ... [--max-lines MAX_LINES]
usage: harness validate ... [--root ROOT] [--shared] [--max-findings MAX_FINDINGS]
```

The purported full command list omits `log reading` and `log override`, which the other documents use, and several options. `registry sync --json` prints text rather than JSON, confirmed by `python3 scratch/more.py registry`.

The examples also depend on files absent from this repository.

```text
3 ERROR validate-research-lane: no such file findings/*.json
3 ERROR lint: no such spec: docs/tasks/004-a.md
3 ERROR gate: cannot read spec ... docs/tasks/001-x.md: No such file or directory
3 ERROR content: no file or folder at harness/ [bad-path]
```

**Smallest fix:** Add both log verbs, correct the option scopes, and mark the examples as consuming-project examples or supply their inputs.

### P3 — Broken or inaccessible references

**`docs/COMMANDS.md:14,20`, `docs/CONTRACTS.md:3,7,76,158,225,274-277`, `harnesslib/rules/research-lane.json:4`**

Run `python3 scratch/edge.py metadata`.

```text
docs/evidence/content-gate-2026-12-17.md False
docs/evidence/mapping-run-2026-10-23/BRIEF.md False
docs/HARNESS_DESIGN.md False
docs/tasks False
AGENTS.md False
checks/simulator.sh False
docs/ROUTE_A_RUNBOOK.md False
docs/ROUTING.md False
docs/reviews True
```

- COMMANDS points to CONTRACTS §11. The published content section is §8.
- Its content-gate write-up is absent.
- The private decision log, design, build plan, field reports and related evidence cannot be checked here. The opening disclosures correctly acknowledge most of this, but D23 is still relied upon to explain citation outcomes.
- CONTRACTS §3 says the estimator reads every file. GUIDE correctly says it is unbuilt. The same present-tense problem occurs with the launcher in §1.4.
- `harness route`, `harness estimate` and `harness checkpoint` each return exit 3 with the built verb list.

**Smallest fix:** Correct §11, remove or label missing links, inline behavior needed for interoperability, and use future tense for planned components.

### P3 — Selftest coverage is overstated in COMMANDS

**`docs/COMMANDS.md:63`, `README.md:21`, `harnesslib/selftest.py:1151-1154`**

Run `python3 scratch/edge.py metadata`.

```text
518 expectations, 12 without reason_contains
```

README gives the correct exception count. COMMANDS implies every case has the reason assertion. The implementation makes it conditional.

**Smallest fix:** Use README's qualification in COMMANDS.

## Secret scan — remaining findings

### P2 — Shallow and empty history can receive a full-history PASS

**`scripts/ci/secret-scan.sh:58-71`, `docs/COMMANDS.md:65`**

Run `bash scratch/scan.sh`.

```text
0 PASS secret-scan: no leaks in 0 commit(s), full history (gitleaks 8.30.1)
...
1 FAIL secret-scan: 1 finding(s) (rules: aws-access-token) ...
true
0 PASS secret-scan: no leaks in 1 commit(s), full history (gitleaks 8.30.1)
```

The second repository contained a deleted synthetic finding. Marking the clean tip as its shallow boundary hid that finding. The workflow's `fetch-depth: 0` prevents the normal CI shallow-checkout case, but the script does not verify completeness itself.

**Smallest fix:** Refuse shallow repositories, failed commit enumeration and zero commits with exit 3.

### P2 — The pre-commit hook does not enforce the CI version

**`scripts/git-hooks/pre-commit:7-15`, `scripts/ci/secret-scan.json:2-4`, `docs/COMMANDS.md:65`**

Run `bash scratch/scan.sh`.

With a local stub reporting version `0.0.0`:

```text
0 stub git
3 ERROR secret-scan: gitleaks 0.0.0 is not the pinned 8.30.1 ...
```

The first result is the hook. It checks availability, then runs whatever executable is on PATH. The second is the CI wrapper, which checks the pin.

**Smallest fix:** Share the version check or describe the hook as using the locally installed version.

### P3 — Every push triggers a workflow, but every push is not guaranteed a completed scan

**`.github/workflows/secret-scan.yml:1-4,7-9,14-16`, `README.md:53`**

Run `python3 scratch/edge.py metadata`.

```text
secret-scan.yml ['push:', 'workflow_dispatch:', 'cancel-in-progress: true', 'fetch-depth: 0']
```

**Not run:** Actual Actions scheduling. A newer push to the same ref cancels the older run. The claim that this is safe assumes the later checkout still reaches the earlier commits, which is not guaranteed after a history rewrite.

**Smallest fix:** Say the workflow is triggered on every push and that runs can be superseded. Disable cancellation if each pushed revision must be checked.

### What the scan gets right

- `src/scripts/ci/secret-scan-controls.sh` passed all seven controls, including clean history, a deleted finding, ignored fingerprint, wrong version, invalid repository, checksum mismatch and failed download.
- `bash scratch/scan.sh` confirmed that an ordinary finding on a different branch is detected and that a subsequently deleted finding remains detectable.
- Missing gitleaks failed closed in both entry points.

```text
3 ERROR secret-scan: gitleaks not found: set GITLEAKS_BIN or run 'secret-scan.sh install DIR'
1 pre-commit: gitleaks is not installed, so the secret scan cannot run.
```

- The local fake archive produced `ERROR secret-scan: checksum mismatch` with exit 3. The missing local archive produced `ERROR secret-scan: download failed` with exit 3. The installer checks SHA-256 before extraction, and the controls verified no binary was left after those failures.

## Verdict

**Block.** Fix the four P1 findings before merging. The remaining documentation should distinguish what the commands enforce, what gate authors must implement, and what the orchestrator or person must do manually.

**What I did not check:** The original repository's history was unavailable. I could not verify the published no-leaks claim, fetch the upstream gitleaks archive, independently confirm its release digest, execute GitHub Actions, or test live provider APIs, real Keychain access, model sessions, macOS notifications, Python 3.11, Linux or Windows. The scan tests used the already-installed pinned binary and synthetic local histories. All changes and reproduction files stayed under `scratch/`.

END-OF-REVIEW