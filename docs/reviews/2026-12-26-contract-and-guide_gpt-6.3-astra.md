# Release review — BLOCK

**I committed an unexcluded private word through a passing pre-commit hook. I also reproduced a spending stop disappearing after a Git merge, and a new metered attempt charging the wrong provider.**

The original reproductions have largely been fixed. The remaining failures include ordinary workflows as well as unusual configurations.

All file references are relative to `src/`. I changed nothing under `src/`. The reproduction scripts and captured results are in `scratch/`. For comparisons with the previous version, I reversed `code-fixes.diff` in `scratch/before/` and verified the resulting Git object names against the diff.

## 1. Disposition of the earlier findings

| Earlier finding | Assessment |
|---|---|
| A1. Harness exclusion beside a nested root | **Closed.** |
| A2. Partial commit checks the wrong index | **Partly closed.** Ordinary partial commits work. Two alternate-index variants still give false PASSes. |
| A3. Invalid staged configuration authorizes exclusions | **Closed.** The original directory substitution and a deeper descendant were refused. |
| A4. Traceback prints private installation path | **Partly closed.** Nested configuration is fixed. A deeply nested staged path still discloses the installation directory. |
| A5. Unicode masking | **Partly closed.** The previous lowercase expansion works. Uppercase conversion has regressed. |
| A6. Indistinguishable masked locations | **Closed.** Five deliberately colliding locations received five distinct names. |
| B1. Merge-only secret missed | **Closed.** Both original merge probes and all ten secret-scan controls passed. |
| B2. Different people's readings and sessions mixed | **Partly closed.** Readings, balances and active overrides are separated. Current-session identification remains wrong. |
| B3. Later record erases spending | **Open.** New attempts retain their provider. Older logs remain vulnerable to later evidence. |
| B4. Unreadable hand-written file overwritten | **Closed.** Original content preserved. |

The additional findings in the earlier report concerning review-record balances, extra `keys` fields, ordinary same-second spending, and differing UTC offsets are fixed in their original reproductions. There are further accounting and ordering failures below.

## 2. Content gate

### P1 — An alternate index can still certify the wrong commit

`harnesslib/content.py:127–135,154,842–845`

The exception for another repository assumes that a different `realpath(GIT_DIR)` establishes a different repository. That comparison can fail even when Git is committing to this very checkout.

I set `GIT_DIR=.git`, selected an external index, and had the pre-commit hook enter a subdirectory before invoking the gate.

**Met in:** contrived — an explicitly selected external index, a relative Git directory, and a hook that changes directories.

```console
$ python3 scratch/tree.py altcd | sed '1s|GIT_INDEX_FILE=.*/|GIT_INDEX_FILE=.../|'
commit 0 hook GIT_DIR=.git GIT_INDEX_FILE=.../lane.index
PASS content: 1 file(s), 1 commit(s), 1 term(s), 0 hits
HEAD paths: ['draft.txt', 'seed']
HEAD:draft.txt flint-orchid
```

A second variant needs no directory change on this case-insensitive filesystem.

```console
$ python3 scratch/tree.py altcase | sed '1s|GIT_INDEX_FILE=.*/|GIT_INDEX_FILE=.../|'
commit 0 hook GIT_DIR=.GIT GIT_INDEX_FILE=.../lane.index
PASS content: 1 file(s), 1 commit(s), 1 term(s), 0 hits
HEAD paths: ['draft.txt', 'seed']
HEAD:draft.txt flint-orchid
```

Neither commit contains an exclusion.

**Smallest fix:** Require positive evidence that an inherited index belongs to another checkout before ignoring it. Resolve relative Git directories against the checkout as well as the invocation directory, compare filesystem identity, and refuse ambiguous cases.

### P1 — A staged path still exposes the installation directory

`harnesslib/content.py:385–390,398,523,857`

The settings depth limit works. `under_a_link` separately recurses once per directory component, with no corresponding protection.

I installed the scratch copy under the listed term `ivory-brook` and used `git update-index --cacheinfo` to stage a path with 1,250 directory components.

**Met in:** contrived — an exceptionally deep index entry, which need not exist on disk.

```console
$ python3 scratch/tree.py deepindex
exit 1 stdout ''
ivory-brook/harnesslib/content.py", line 390, in under_a_link
RecursionError: maximum recursion depth exceeded
```

`--json` returned no JSON. Python 3.11 and 3.13 both disclosed the listed directory.

**Smallest fix:** Walk the directory components iteratively. Convert failures on excessive paths into sanitized content ERRORs.

### P1 — Configuration output prints a listed word

`harnesslib/config.py:345–350,369–370,378–391`; `docs/CONTRACTS.md:365`

The configuration reporter hides the `terms` and `notes` fields but prints exclusion patterns verbatim. A project exclusion containing a personal term discloses it even before the settings have been staged.

**Met in:** everyday use — exclude a directory named after a private project, then inspect or check the configuration.

```console
$ python3 scratch/tree.py config
config show content 0 ['  exclude = ["flint-orchid/*"]  [project]']
config check content --json 0 {'notes': '<1 value(s), not shown>', 'exclude': ['flint-orchid/*'], 'terms': '<1 value(s), not shown>'}
content check 3 []
```

**Smallest fix:** Mask exclusion values against the personal terms in both reporting formats, or report only their count.

### P2 — Uppercase masking has regressed

`harnesslib/content.py:270–274,306–312`

The new case-folding implementation fixes the earlier combining-dot reproduction. It loses protection for a dotless `ı` whose uppercase spelling is `I`. The previous implementation covered that spelling.

**Met in:** everyday use — a listed name contains a dotless `ı`, and a filename uses its uppercase spelling. Another term causes the filename to be displayed.

```console
$ python3 scratch/tree.py upper
term zıvola upper ZIVOLA
before error <term 1>.txt:1: term 2 [private-term] <term 1>.txt
after error ZIVOLA.txt:1: term 2 [private-term] ZIVOLA.txt
```

Both text and JSON disclose the uppercase spelling.

**Smallest fix:** Retain the new span mapping and also cover uppercase equivalents. Add a control testing the actual uppercase conversion alongside the lowercase controls.

### P2 — An ordinary hook checking a linked worktree now refuses a clean tree

`harnesslib/content.py:127–135,138–154`

A main-checkout hook can inherit `GIT_INDEX_FILE=.git/index` without receiving `GIT_DIR`. When it invokes the gate with `--root` pointing at a linked worktree, the new check treats the main checkout's index as an ambiguous external index.

The same hook ran the previous and current versions consecutively.

**Met in:** everyday use — maintain a linked worktree for a lane and check it from the main checkout's pre-commit hook.

```console
$ python3 scratch/tree.py otherroot
commit 1 GIT_DIR= GIT_INDEX_FILE=.git/index
PASS content: 1 file(s), 1 commit(s), 1 term(s), 0 hits
ERROR content: GIT_INDEX_FILE names an index outside this repository's git folder, so it cannot be told whether the next commit is made of that one or of the usual one. Take the setting out (`env -u GIT_INDEX_FILE ...`), or keep that index in the git folder [index-elsewhere]
```

**Smallest fix:** Identify the invoking checkout separately from an explicitly requested root. Discard its inherited index when those are demonstrably different checkouts.

### P2 — Generated location text can reconstruct a listed term

`harnesslib/content.py:323,450–467`

The collision allocator guarantees distinct locations. It adds its suffix after masking, so the resulting location can itself equal a listed string. The harness's own leak checker rejects both outputs.

**Met in:** contrived — a listed string matching the constructed location and collision suffix, here `x<term 1> (place 1 of 2)*`.

```console
$ python3 scratch/tree.py suffix
error x<term 1> (place 1 of 2)*:1: term 2 [private-term]
["the text output holds string 3 of the case's private ones", "the --json output holds string 3 of the case's private ones"]
```

**Smallest fix:** Check the completed display names against the terms when allocating them, including generated suffixes.

## 3. Scoreboard and log

For the balance reproductions, the starting balance is $4 and the reserve is $2. The printed tuples contain the balance row, reported spending, unattributed calls and `stopped`. `None` means unknown. Every scoreboard marked `PASS` below passed evidence-log validation.

### P1 — Merging another branch lifts a spending stop in an older log

`harnesslib/scoreboard.py:325–355`; `docs/CONTRACTS.md:187`

The previous writer recorded a $3 attempt with model `finch`, uniquely registered to `aqua`. The new scoreboard correctly stopped spending.

I then merged a branch containing another person's earlier-dated task with the same task ID, routed to `mist`. The scoreboard discarded the model evidence and moved all $3 away from `aqua`.

**Met in:** everyday use — upgrade an existing project and merge independently written logs from branches that worked on the same task.

```console
$ python3 scratch/finance.py oldmerge
before PASS [('aqua:balance', 3.0, 0, True)]
parents 2
Lark attempt 2026-12-20T08:05:00+00:00 001-bud finch {'basis': 'metered', 'cost_equiv_usd': None, 'spend_usd': 3.0}
Pip task 2026-12-20T08:02:00+00:00 001-bud None mist
merged PASS [('aqua:balance (Lark)', 0.0, 0, False), ('aqua:balance (Pip)', None, None, None)]
```

The documented `--ts` option also reproduces this through a later append.

```console
$ python3 scratch/finance.py oldback | grep PASS
before PASS [('aqua:balance', 3.0, 0, True)]
PASS log: appended task to .harness/log/2026-12-20_Pip_deadbeef.jsonl (record 2)
after PASS [('aqua:balance (Lark)', 0.0, 0, False), ('aqua:balance (Pip)', None, None, None)]
```

**Smallest fix:** For provider-less historical attempts, retain independent model evidence when considering another session's task. Conflicting evidence must produce unknown. A record timestamp alone cannot establish what evidence existed when the attempt was written.

### P1 — The same-second safeguard fails when the model is absent

`harnesslib/scoreboard.py:342–357`

When an older attempt names neither provider nor model, the scoreboard initially reports unknown. A second person's task in that same second supplies a single provider. The attempted fallback to model evidence adds nothing, so the new task alone settles the charge.

**Met in:** contrived — a provider-less and model-less older attempt, followed by another session's task with the same timestamp and task ID.

```console
$ python3 scratch/finance.py unresolved | grep -E 'before|after'
before PASS [('aqua:balance', 0.0, 1, None)]
after PASS [('aqua:balance (Lark)', 0.0, 0, False), ('aqua:balance (Pip)', None, None, None)]
```

**Smallest fix:** Preserve the unresolved possibility when no independently established provider exists. A tied cross-log task cannot establish one by itself.

### P1 — Two different log files are treated as having a shared append order

`harnesslib/scoreboard.py:138–149,383–384,544`; `docs/CONTRACTS.md:187`

The same-second exception compares actor and session ID. The contract requires the spend and reading to be in the **same log**. The scoreboard discards the filenames before making that comparison.

I merged two files with identical actor and session IDs, started on different dates. The newer file sorted after the charge and erased it.

**Met in:** contrived — reuse an actor's session ID on separate branches across midnight, with equal timestamps for the spend and balance reading.

```console
$ python3 scratch/finance.py split
before PASS [('aqua:balance', 3.0, 0, True)]
2026-12-20_Lark_face1234.jsonl attempt 2026-12-21T00:01:00+00:00
2026-12-21_Lark_face1234.jsonl session_start 2026-12-21T00:01:00+00:00
merged PASS [('aqua:balance', 0.0, 0, False)]
```

**Smallest fix:** Retain source filename and line number. Use append order only within the identical source file.

### P1 — Metered spillover is charged to a subscription plan

`harnesslib/log.py:579–602`; `harnesslib/scoreboard.py:338–340,386–388`; `docs/CONTRACTS.md:311`

A valid registry says that plan `sprig` spills to prepaid provider `aqua`. The plan is at 100%. A metered attempt on its routed task records `sprig` as the billed provider.

The scoreboard knows where the plan spills but counts no spending against that balance.

**Met in:** everyday use — reach a subscription limit, authorize a paid call, and record its actual cost using the task's existing routing.

```console
$ python3 scratch/finance.py spill
PASS config: registry ok
PASS log: appended attempt to .harness/log/2026-12-20_Lark_face1234.jsonl (record 3)
spill aqua cost {'basis': 'metered', 'cost_equiv_usd': None, 'spend_usd': 3.0, 'provider': 'sprig'}
balance PASS [('aqua:balance', 0.0, 0, False)]

$ python3 scratch/finance.py spillfixed | tail -1
balance PASS [('aqua:balance', 3.0, 0, True)]
```

The second command explicitly supplied `--provider aqua`.

**Smallest fix:** Require a metered billing provider for metered spending. Resolve a configured spill destination or require the caller to name the actual paid pool. Treat historical charges assigned to incompatible plan providers conservatively.

### P1 — An unchecked decision field can make unresolved spending disappear

`harnesslib/scoreboard.py:338–340`; `harnesslib/rules/evidence-log.json:200–208`

The decision fix reads `cost.provider` correctly when present. It still accepts a top-level `provider` as a fallback, although the decision schema does not validate that field.

The same $3 decision without a billing provider produces unknown. Adding the extra field `provider: "mist"` makes `aqua` appear safe.

**Met in:** contrived — an older or custom decision producer includes a top-level provider while omitting `cost.provider`.

```console
$ python3 scratch/finance.py plain | tail -1
 PASS [('aqua:balance', 0.0, 1, None)]

$ python3 scratch/finance.py noacct | tail -2
cost and extra [({'basis': 'metered', 'spend_usd': 3}, 'mist')]
balance PASS [('aqua:balance', 0.0, 0, False)]
```

**Smallest fix:** Remove the unvalidated fallback. If historical top-level providers are supported, define and validate that compatibility format explicitly.

### P2 — A missing provider becomes a definite charge in a one-provider registry

`harnesslib/scoreboard.py:356–357,389–393`

Unresolved spending is represented by the set of all registered providers. With exactly one provider, that set is indistinguishable from a resolved charge.

An older attempt routed to missing provider `mist` was charged to `aqua` and triggered a definite stop.

**Met in:** everyday use — simplify a project's registry to its one remaining provider, then read older logs containing a retired provider.

```console
$ python3 scratch/finance.py onlyattempt
PASS config: registry ok
charged PASS [('aqua:balance', 3.0, 0, True)]
```

**Smallest fix:** Represent unresolved attribution explicitly, independently of the number of candidate providers.

### P2 — A model can still resolve to a nonexistent provider

`harnesslib/log.py:593–602`; `docs/CONTRACTS.md:187,220`

The new registry membership check covers task routing. The model-resolution branch checks the number of results and returns the sole result without verifying its membership.

**Met in:** everyday use — misspell a model's provider while editing the registry and record a metered attempt before checking that configuration.

```console
$ python3 scratch/finance.py dangling
FAIL config: registry 1 error(s): unknown-provider x1; fix the layer that sets them (a personal layer that breaks a rule is not applied)
PASS log: appended attempt to .harness/log/2026-12-20_Lark_face1234.jsonl (record 2)
{'basis': 'metered', 'cost_equiv_usd': None, 'spend_usd': 3.0, 'provider': 'aquaa'}
```

**Smallest fix:** Apply the same provider membership check to every resolution path before writing `cost.provider`.

### P2 — Another person's open session becomes current

`harnesslib/scoreboard.py:166,189,552,668–669`

The author acknowledged the two-open-session case. It also happens after the actual user's session has closed. The scoreboard hides the other person's overdue session from the open count.

**Met in:** contrived — two actors use the same session ID, for example through a shared launcher setting.

```console
$ python3 scratch/finance.py ended
running as Pip
PASS scoreboard: 2 session(s), 0 open, 0 attempt(s), 0 null-field flag(s)
[('Lark', 'current'), ('Pip', 'closed')]
```

**Smallest fix:** Match the current session using both identity and session ID. With no reliable actor identity, leave ambiguous sessions open.

### P2 — Equal-time readings give the override and scoreboard different resets

`harnesslib/log.py:424–430,452`; `harnesslib/scoreboard.py:203–212`

`build_override` reads all records and appends the current file's records again. With tied timestamps, this changes which reading wins. The scoreboard reads each file once.

**Met in:** contrived — the same actor records different reset times in two sessions during the same second.

```console
$ python3 scratch/finance.py tie
PASS log: appended override to .harness/log/2026-12-20_Lark_face1234.jsonl (record 2)
reset 2026-12-20T10:00:00+00:00 override until 2026-12-20T12:00:00+00:00
```

**Smallest fix:** Share the reading-selection routine, remove the duplicated records, and resolve conflicting cross-file ties conservatively.

### P2 — Rerouting changes earlier first-try results

`harnesslib/scoreboard.py:419–440`

The changed first-try calculation retains only the last task record per session and uses it for every attempt. Two successful attempts using different models become one sample for the second model.

**Met in:** everyday use — retry or rerun a task with a different model during the same session.

```console
$ python3 scratch/finance.py timefirst
PASS log: appended attempt to .harness/log/2026-12-20_Lark_face1234.jsonl (record 5)
[('finch', 'aqua'), ('jay', 'mist')]
PASS {'jay effort unknown | text': {'n': 1, 'passed': 1, 'rate': 1.0}}
```

Task type also remains globally keyed by task ID. Another person's later task can change the earlier attempt's classification.

```console
$ python3 scratch/finance.py type
PASS {'finch effort unknown | text': {'n': 1, 'passed': 1, 'rate': 1.0}}
PASS log: appended task to .harness/log/2026-12-20_Pip_deadbeef.jsonl (record 2)
PASS {'finch effort unknown | paper': {'n': 1, 'passed': 1, 'rate': 1.0}}
```

**Smallest fix:** Associate each attempt with its preceding task record in its own actor/session, including task type, before grouping samples.

### P2 — Valid decision spending can crash the new scoreboard

`harnesslib/scoreboard.py:392–399`; `harnesslib/rules/evidence-log.json:19,35–45`

The new decision accounting adds arbitrary JSON integers to a floating-point accumulator. A 401-digit nonnegative integer passes validation and crashes the scoreboard. The preceding implementation completed on the same log.

**Met in:** contrived — a decision producer supplies an extremely large integer as its metered cost.

```console
$ python3 scratch/finance.py bignumber
PASS log: appended decision to .harness/log/2026-12-20_Lark_face1234.jsonl (record 2)
PASS validate-evidence-log: 1 file(s), 2 record(s), 0 errors, 0 warning(s)
PASS scoreboard: 1 session(s), 0 open, 0 attempt(s), 0 null-field flag(s)
OverflowError: int too large to convert to float
```

Two individually finite `1e308` charges instead produced a successful board containing nonstandard JSON `Infinity`.

```console
$ python3 scratch/finance.py agg | tail -2
PASS inf
True
```

**Smallest fix:** Check representability and accumulated totals before using them. Return a controlled unknown or ERROR for historical values outside the supported range, and enforce finite JSON output.

## 4. Changed documentation

The first-run guide produced all six records, merged the branch and reported the expected first-try result. The revised claims concerning on-disk project gate settings, unknown routing engines with a valid model, boolean spec versions, unpinned working-copy citations and UTF-8 decoding were confirmed. The counts are correct at 577 controls, 12 without `reason_contains`, and 35 and 23 mutations.

The accounting and index claims contradicted above also need correction. Four further document discrepancies remain.

### P2 — Invalid personal gate settings can still allow the gate to run

`docs/CONTRACTS.md:103,338`; `harnesslib/gate.py:128–138`

Section 2 promises an ERROR before execution for invalid gate configuration. Section 7 correctly documents the personal-layer fallback.

I allowed a synthetic variable in the project, removed it in the personal layer, then made the personal JSON unreadable.

**Met in:** everyday use — a person makes a syntax error while editing their private environment restrictions.

```console
$ python3 scratch/docs.py envsmall
drop 0 PASS bud: absent
malformed 3 ERROR config: gate: 0 PASS bud: violet
```

**Smallest fix:** Qualify §2. A malformed personal layer is ignored, and the project's allowlist resumes effect.

### P2 — The citation table overstates the URL and readability checks

`docs/CONTRACTS.md:257–267`; `harnesslib/validate.py:268–275`; `harnesslib/repo.py:61–69`

A bare `https://` passes. A valid uppercase URL scheme fails. A tracked unreadable file with no URL passes without warning.

**Met in:** everyday use — cite an artifact containing uppercase URL schemes or a tracked file whose permissions prevent the reviewer from reading it.

```console
$ python3 scratch/docs.py citation | head -4
plain 1 FAIL validate-research-lane: 1 error(s) in 1 of 1 file(s): artifact-cites-no-urls x1
empty host 0 PASS validate-research-lane: 1 file(s), 1 record(s), 0 errors, 0 warning(s)
upper 1 FAIL validate-research-lane: 1 error(s) in 1 of 1 file(s): artifact-cites-no-urls x1
unreadable 0 PASS validate-research-lane: 1 file(s), 1 record(s), 0 errors, 0 warning(s)
```

**Smallest fix:** Distinguish permission failures from absent files. Document the actual lowercase substring test or implement the stated URL check.

### P3 — An unavailable registry still produces pace rows

`docs/CONTRACTS.md:177,330`; `harnesslib/scoreboard.py:75–81,201–225`

The scoreboard announces that there are no pace lines while returning a usage row with no policy. Balance rows disappear entirely.

**Met in:** everyday use — inspect existing logs with an unreadable registry or a registry symlink.

```console
$ python3 scratch/finance.py reglinkshort
PASS log: appended attempt to .harness/log/2026-12-20_Lark_face1234.jsonl (record 2)
no pace lines ['sprig:session']
```

**Smallest fix:** Say that previously logged usage may still be displayed without pacing calculations, while configured balance and key rows are unavailable.

### P3 — README still promises unconditional lint checks

`README.md:15`; `harnesslib/lint.py:477–481,517–520`

The default exemption permits a recognized bullet without backticks. Project settings can remove the parallel shared-owner error.

**Met in:** everyday use — use the shipped human-review exemption or the documented shared-owner setting.

```console
$ python3 scratch/docs.py lint | sed -n '1p;5p'
- Result is filled in 0 PASS lint: 1 spec(s), 0 lane file(s), 0 warning(s)
off 0 PASS lint: 2 spec(s), 0 lane file(s), 0 warning(s)
```

**Smallest fix:** Carry the contract's exemption and configurability qualifications into the README.

## Verification

| Command | Result |
|---|---|
| `python3 src/bin/harness selftest content` | 136 passed |
| `python3 src/bin/harness selftest scoreboard` | 42 passed |
| `python3 src/bin/harness selftest config` | 54 passed |
| `python3 src/bin/harness selftest registry` | 70 passed |
| `python3 scratch/offline.py` | 67 log controls passed, 14 key controls skipped |
| `src/scripts/ci/secret-scan-controls.sh` | 10 passed |
| `bash earlier-probes/merge.sh` | Both merge-only findings detected |
| `bash earlier-probes/guide.sh` | Passed |
| Targeted content mutation proof | 6 of 35 mutations, 0 wrong |

I reran the earlier individual probes. Two assumptions in the old balance script required adjustment in `scratch/b.py` because unknown rows now omit spending fields and refused attempts return ERROR. Those were probe failures.

Additional successful checks included ordinary and partial commits, `commit -a`, interactive patch selection, linked-worktree commits, amended commits, automatic and manual merges, CRLF settings, nested roots, configuration depth boundaries, actor-specific overrides, and same-second spending across different actors.

`bash scratch/reproduce.sh` rebuilds the previous-version comparison copy. `bash scratch/final-probes.sh` reruns the principal findings. Captured output is in `scratch/recheck.out`.

## Verdict

**Block.** The content gate can certify the wrong commit and disclose private information. The scoreboard can clear a spending stop after merging valid logs, and the new writer can omit real prepaid spending from the relevant balance.

**What I did not check:** The remaining 29 content mutations, execution of the scoreboard/log/registry mutation proof, the 14 key-related log controls, unrelated selftest groups, concurrent filesystem changes, live provider or Keychain access, CI, unpublished repository history, Linux or Windows. The main review used Python 3.13.7 on macOS. I repeated the principal index, disclosure, legacy accounting, spillover, reset and actor reproductions on Python 3.11.17.

END-OF-REVIEW