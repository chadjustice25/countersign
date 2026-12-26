# Outside review — block both merges

**I obtained two false content PASSes, committed a listed word without its exclusion in both cases, and reproduced a disclosure through a traceback. A later log record can still lift a spending stop.**

The ordinary partial-commit fix works. The merge-only secret scan and unreadable-file registry fixes work. The corrected first-run guide works.

All file references below are relative to `src/`. Reproduction scripts and captured output are under `scratch/`. I changed nothing under `src/`.

## A. Content gate

| Earlier finding | Assessment |
|---|---|
| 1. Harness exclusion beside a nested root | **Closed.** Rejected correctly. |
| 2. Partial commit checks the wrong index | **Partly closed.** Ordinary partial commits work. An alternate commit index can still produce a false PASS. |
| 3. Invalid staged configuration authorizes exclusions | **Open.** The original three cases are fixed. A different staged pathname still works. |
| 4. Traceback prints private installation path | **Open.** A deeply nested object reaches an unprotected recursive merge. |
| 5. Unicode masking disagrees with leak checking | **Partly closed.** The accented-letter control works. A Unicode lowercase expansion still disagrees. |
| 6. Indistinguishable masked locations | **Partly closed.** Both JSON entries survive and are numbered. The numbering itself can collide. |

### P1 — A staged directory can authorize an unstaged exclusion

`harnesslib/content.py:414–421`

`git ls-files` returns descendants of a directory matching the requested path. The expression accepts any single regular stage-zero entry without checking its actual pathname.

I staged `.harness/content.json/copy`, replaced the directory on disk with a regular `.harness/content.json` containing the same bytes, and committed through a pre-commit hook running `content check --history`.

```console
$ python3 scratch/a.py child
.harness/content.json/copy
commit 0 PASS content: 2 file(s), 1 excluded, 1 commit(s), 1 term(s), 0 hits
HEAD paths: ['.harness/content.json/copy', 'draft.txt', 'seed']
HEAD:draft.txt flint-orchid
```

The resulting commit has no project configuration file at the required path.

**Smallest fix:** Require the pathname following the tab in the index entry to equal `.harness/content.json` exactly. Add this directory-to-file replacement as a negative control.

### P1 — An alternate index can still certify the wrong commit

`harnesslib/content.py:121–145`; `docs/CONTRACTS.md:370,385`

Git accepts an explicitly supplied index outside its administrative directory. The hook inherits that index, but `commit_index` discards it solely because of its location.

I initialized the alternate index from HEAD, staged the private file there, and committed using that same environment.

```console
$ python3 scratch/a.py external
commit 0 PASS content: 1 file(s), 1 commit(s), 1 term(s), 0 hits
HEAD paths: ['draft.txt', 'seed']
HEAD:draft.txt flint-orchid
```

This requires an explicitly selected alternate index. The ordinary `git commit --only` reproduction is fixed.

The contract also still says inherited `GIT_INDEX_FILE` is always set aside, including for partial commits. The new implementation demonstrably follows an index inside the checkout's Git directory.

```console
$ python3 scratch/a.py local
0 PASS content: 1 file(s), 1 term(s), 0 hits
1 error draft.txt:1: term 1 [private-term]
FAIL content: 1 hit(s) of 1 term(s) in 1 place(s), in 2 file(s): private-term x1
```

**Smallest fix:** Refuse certification when the commit uses an alternate index whose relationship to this checkout cannot be established. Preserve the unrelated-repository environment protection. Correct both contract paragraphs.

### P1 — Deep configuration still prints a listed installation path

`harnesslib/config.py:78–97,233–234,245–249,290–295`

The new exception handler covers JSON decoding. Python 3.13 can successfully decode a deeply nested object that subsequently exhausts recursion during `merge`.

I installed a scratch copy under a listed directory name and staged the nested project configuration.

```console
$ python3 scratch/a.py deep
depth 995 exit 1 stdout ''
ivory-brook/harnesslib/config.py", line 97, in merge
RecursionError: maximum recursion depth exceeded
```

`--json` produced no JSON. The traceback printed the listed name.

```console
$ python3.11 scratch/a.py deep
no traceback
```

**Smallest fix:** Catch `RecursionError` around the complete private configuration load and merge, returning a sanitized `LoadError`. Add a nested-object control alongside the existing nested-array control.

### P2 — Unicode lowercase expansion still fails the leak checker

`harnesslib/content.py:253–255,285–297`; `harnesslib/selftest.py:905`

The lowercase spelling of `İrima` contains an `i` followed by a combining dot. Python's case-insensitive regular expression misses that spelling, while the harness's own leak checker recognizes it.

```console
$ python3 scratch/a.py mask
error xi̇rima.txt:1: term 2 [private-term]
[{'id': 'private-term', 'where': 'xi̇rima.txt', 'line': 1, 'term': 2}]
["the text output holds string 1 of the case's private ones", "the --json output holds string 1 of the case's private ones"]
```

The implementation's introductory comment acknowledges a decomposition limitation. The leak checker and published masking promise still disagree.

**Smallest fix:** Find display spans using the same Unicode lowercase operation as the leak checker, retaining a mapping back to original character positions.

### P3 — The place suffix can itself collide

`harnesslib/content.py:424–434`

A third filename can already end with the generated suffix.

```console
$ python3 scratch/a.py collision
1 error x<term 1> (place 1 of 2):1: term 2 [private-term]
error x<term 1> (place 2 of 2):1: term 2 [private-term]
error x<term 1> (place 1 of 2):1: term 2 [private-term]
FAIL content: 3 hit(s) of 1 term(s) in 3 place(s), in 4 file(s): private-term x3
```

JSON also contained identical first and third `where` values.

**Smallest fix:** Allocate displayed names against the complete set of existing and previously allocated names.

### Ordinary use

I found no inappropriate exclusion ERROR in the ordinary cases I ran.

| Command | Result |
|---|---|
| `python3 scratch/a.py ordinary` | CRLF configuration PASS, unstaged notes ERROR, staged notes and `commit -a` PASS |
| `python3 scratch/a.py nested` | Nested root and linked worktree PASS, unstaged worktree configuration and harness-only exclusion ERROR |
| `python3 scratch/a.py partial` | Ordinary index PASS, partial commit correctly refused |
| `python3 scratch/a.py staged` | Duplicate keys, committed terms, staged link and deeply nested staged JSON all refused |
| `python3 scratch/a.py two` | Two distinct numbered locations in text and JSON |

## B. Log, scoreboard, registry and secret scan

| Earlier finding | Assessment |
|---|---|
| 1. Merge-only secret missed | **Closed.** Independently confirmed with two-parent merges. |
| 2. Different people's plans and balances mixed | **Partly closed.** The new pace rows work, but sessions and active overrides still mix actors. |
| 3. Later task record erases spending | **Open.** Fixed when the original task precedes the attempt. Still reproducible otherwise. |
| 4. Unreadable hand-written file overwritten | **Closed.** Original contents preserved, including when the directory was unreadable. |

The balance probes below print the provider, reported spend since the reading, and `stopped`. The starting balance is $4, the reserve $2, and the attempt costs $3. Every displayed scoreboard passed log validation.

### P1 — A later task can still erase earlier spending

`harnesslib/scoreboard.py:303–327`; `docs/CONTRACTS.md:187`

When no task preceded the attempt, `billed_pools` searches **all** task records, including records written afterwards. A later task therefore replaces the provider inferred from the attempt's uniquely registered model.

```console
$ python3 scratch/b.py other
validated 1 session(s) [('aqua:balance', 3.0, True)]
validated 2 session(s) [('aqua:balance', 0.0, False)]

$ python3 scratch/b.py late
validated 1 session(s) [('aqua:balance', 3.0, True)]
validated 1 session(s) [('aqua:balance', 0.0, False)]
```

The first reproduction adds the task in another person's session. The second adds it later in the original session.

The original ordering now works.

```console
$ python3 scratch/b.py early
validated 1 session(s) [('aqua:balance', 3.0, True)]
validated 2 session(s) [('aqua:balance', 3.0, True)]
```

**Smallest fix:** Persist the resolved provider when writing a metered attempt. For existing logs, exclude subsequent task records from attribution and preserve an unknown balance where the earlier evidence is insufficient.

### P1 — A review record can lift a spending stop

`harnesslib/scoreboard.py:170–178,185–193,335–340`; `docs/CONTRACTS.md:212`

The scoreboard consumes `balances` from every record type. The validator permits extra fields and does not validate a review's `balances`.

I appended an otherwise valid review with an extra balance entry lacking even a source. It reset the balance calculation.

```console
$ python3 scratch/b.py extra
validated 1 session(s) [('aqua:balance', 3.0, True)]
PASS log: appended review to .harness/log/2026-12-20_Lark_face1234.jsonl (record 4)
validated 1 session(s) [('aqua:balance', 0.0, False)]
```

**Smallest fix:** Consume balances and usage only from record types whose schemas validate them. Apply the same restriction to key readings and reset selection.

### P1 — Two actors with the same session ID share a session

`harnesslib/scoreboard.py:129–140,155–165`; `docs/CONTRACTS.md:177`; `docs/GUIDE.md:280`

Lark and Pip wrote separate valid files using the same session ID. Lark started at 10%. Pip started at 90% and ended at 98%. Lark never ended.

```console
$ python3 scratch/b.py actor
PASS scoreboard: 1 session(s), 0 open, 0 attempt(s), 0 null-field flag(s)
[('Lark', 'closed', {'sprig/bud:session': 10}, {'sprig/bud:session': 98})]
[('sprig:session (Lark)', 10), ('sprig:session (Pip)', 98)]
```

The pace rows are correct. The session table assigns Pip's ending reading to Lark and silently closes Lark's open session.

**Smallest fix:** Key sessions by `(actor, session_id)` throughout the scoreboard, including task attribution and null-field grouping.

### P1 — Spending in the balance reading's second disappears

`harnesslib/log.py:213–216`; `harnesslib/scoreboard.py:350–353`

The writer records whole seconds. The scoreboard discards attempts whose timestamp equals the balance timestamp, even when the file establishes that they were appended later.

```console
$ python3 scratch/b.py same-second
validated 1 session(s) [('aqua:balance', 0.0, False)]
[('session_start', '2026-12-20T08:00:00+00:00', None), ('task', '2026-12-20T08:00:00+00:00', None), ('attempt', '2026-12-20T08:00:00+00:00', 3.0)]
```

This is a remaining accounting defect, independent of the rerouting fix.

**Smallest fix:** Use record order to break timestamp ties within a log. Treat unresolved cross-log ordering conservatively.

### P2 — Actor isolation disappears from two scoreboard outputs

`harnesslib/scoreboard.py:183–198,237–244,276–294`

With two simultaneous overrides, both pace rows are correctly marked. The JSON `overrides.active` object retains only Pip's override.

```console
$ python3 scratch/b.py override
PASS log
PASS log
pace [('sprig:session (Lark)', 'Lark'), ('sprig:session (Pip)', 'Pip')]
active {'sprig:session': {'by': 'Pip', 'reason': 'test', 'expires_at': '2026-12-20T11:00:00+00:00'}}
```

With only Lark having recorded a balance, Pip's current session receives a single unlabelled balance above reserve.

```console
$ python3 scratch/b.py single
[('Lark', 'closed'), ('Pip', 'current')]
[('aqua:balance', 4, False)]
```

**Smallest fix:** Preserve actor identity in active overrides and balance rows even when only one actor supplied that provider's evidence. Show unknown for a person with no reading.

### P2 — The new actor-discovery code crashes on a valid log

`harnesslib/scoreboard.py:170–175`

A review with an extra `keys: 2` field passes validation. With no key policy configured, the previous scoreboard handled it. The new `people()` unconditionally iterates that integer.

I reversed the scoreboard diff in `scratch/before/` and verified its Git object name against the diff.

```console
$ python3 scratch/b.py extra-crash
PASS log: appended review to .harness/log/2026-12-20_Lark_face1234.jsonl (record 2)
PASS validate-evidence-log: 1 file(s), 2 record(s), 0 errors, 0 warning(s)
before 0 PASS scoreboard: 1 session(s), 0 open, 0 attempt(s), 0 null-field flag(s)
after 1 TypeError: 'int' object is not iterable
```

**Smallest fix:** Restrict actor discovery to validated reading groups and check their container types.

### P2 — Reset selection compares timestamps as strings

`harnesslib/log.py:419–429`; `docs/CONTRACTS.md:176,221`

The actor filter works. Different UTC offsets can still make the older reading win, extending an override two hours beyond the latest reported reset.

```console
$ python3 scratch/b.py offset
PASS log
reset 2026-12-20T10:00:00+00:00 override until 2026-12-20T14:00:00+02:00
```

**Smallest fix:** Compare parsed offset-aware datetimes when selecting the latest reading.

### Confirmed fixes

- `bash scratch/merge.sh` detected the synthetic finding in both an added file and a symlink-to-file change introduced during a merge. Both commits had two parents.
- `python3 scratch/b.py registry` returned ERROR before writes for the write-only file and unreadable directory. The original file still contained `iris`. Invalid UTF-8 without a marker correctly blocked sync.
- `python3 scratch/b.py reset` refused Pip's override when only Lark had reported a reset, then accepted Lark's own override.

## C. Corrected documents

### First run — successful

`bash scratch/guide.sh` ran the guide's §2 shell blocks in a fresh home and repository, with the checkout's executable on PATH and a synthetic Git author configured.

```text
PASS lint: 1 spec(s), 0 lane file(s), 0 warning(s)
none effort unknown | text-file: 0/1 = 0%
gates: 2 attempt(s), PASS 1, FAIL 1, ERROR 0, ERROR rate 0
PASS scoreboard: 1 session(s), 0 open, 2 attempt(s), 0 null-field flag(s)
```

All six records were written, the branch was merged and the evidence was committed. The guide's hook example also rejected malformed matching JSON and stayed silent with empty outputs.

### P2 — The promised metered-provider check is incomplete

`docs/CONTRACTS.md:187,220`; `harnesslib/log.py:575–591`; `harnesslib/scoreboard.py:321–327,355–357`

A readable, valid registry does not ensure that a metered attempt has a known provider. A misspelt routing provider is accepted without checking that it exists. An entirely missing provider and model are accepted too.

```console
$ python3 scratch/b.py misroute
PASS log: appended task to .harness/log/2026-12-20_Lark_face1234.jsonl (record 2)
PASS log: appended attempt to .harness/log/2026-12-20_Lark_face1234.jsonl (record 3)
spend 0.0 unattributed 0 stopped False

$ python3 scratch/b.py missing
PASS log: appended attempt to .harness/log/2026-12-20_Lark_face1234.jsonl (record 2)
spend 0.0 unattributed 0 stopped False
```

**Smallest fix:** Require a known provider or uniquely resolvable model for metered attempts. Count unresolved spending as unknown. Until then, describe the narrower ambiguity check in §3.4.

### P2 — Gate environment settings need not be committed

`docs/CONTRACTS.md:103`; `docs/GUIDE.md:202`; `harnesslib/gate.py:128–146`

The documents promise that an environment value reaches a gate only through committed project settings or the work order. An untracked `.harness/gate.json` is sufficient.

I used a synthetic environment variable and a gate reporting whether it received it.

```console
$ python3 scratch/c.py gate
0 PASS bud: absent
?? .harness/gate.json
0 PASS bud: saw violet
```

**Smallest fix:** State that the runner reads the project configuration on disk and that ensuring it is committed and reviewed is the orchestrator's responsibility.

### P2 — Lint still promises checks it does not make

`docs/CONTRACTS.md:39,57,65,76`; `README.md:15`; `harnesslib/lint.py:274,427–434,477–481,517–520`

Relevant output from `python3 scratch/c.py lint`:

```text
routing {'model': 'finch'} 0 PASS lint: 1 spec(s), 0 lane file(s), 0 warning(s)
routing {'engine': 'bogus', 'model': 'finch'} 0 PASS lint: 1 spec(s), 0 lane file(s), 0 warning(s)
spec_version True 0 PASS lint: 1 spec(s), 0 lane file(s), 0 warning(s)
* missing 0 PASS lint: 1 spec(s), 0 lane file(s), 0 warning(s)
off 0 PASS lint: 2 spec(s), 0 lane file(s), 1 warning(s) 0 PASS lint: 2 spec(s), 0 lane file(s), 0 warning(s)
```

The final line is plain lint followed by `--parallel`, with `checks.shared-owner` disabled. Both orders own the same file.

**Smallest fix:** Document that an engine can be missing or unknown, boolean `true` passes the version comparison, and parallel ownership enforcement is configurable. Give README the contract's existing qualification about recognized Done-when bullets.

### P2 — Citation validation can pass an artifact that the commit does not support

`docs/CONTRACTS.md:256–265`; `harnesslib/validate.py:245–275`

The new table still omits the distinction between a tracked artifact's committed contents and its working copy. I committed a text artifact with no URL, then added a URL only on disk.

```console
$ python3 scratch/c.py research
plain 1 FAIL validate-research-lane: 1 error(s) in 1 of 1 file(s): artifact-cites-no-urls x1
only disk 0 PASS validate-research-lane: 1 file(s), 1 record(s), 0 errors, 0 warning(s)
pinned 1 FAIL validate-research-lane: 1 error(s) in 1 of 1 file(s): artifact-cites-no-urls x1
NUL 1 FAIL validate-research-lane: 1 error(s) in 1 of 1 file(s): artifact-cites-no-urls x1
invalid UTF8 0 PASS validate-research-lane: 1 file(s), 1 record(s), 0 errors, 1 warning(s)
```

The binary warning also specifically means UTF-8 decoding failed. A NUL-containing file can still receive the text-file verdict.

**Smallest fix:** Specify the working-copy read for unpinned citations and the exact binary test.

### P3 — The mutation count is stale

`README.md:60`

```console
$ python3 scratch/count.py
557 cases, 12 without reason_contains
29 mutations
```

The README says 14 breakages. The supplied proof contains 29.

**Smallest fix:** Change 14 to 29. The selftest count and reason-assertion exception count are correct.

## Verification

| Command | Result |
|---|---|
| `python3 src/bin/harness selftest content` | 131 passed |
| `python3 src/bin/harness selftest scoreboard` | 32 passed |
| `python3 src/bin/harness selftest registry` | 70 passed |
| `src/scripts/ci/secret-scan-controls.sh` | 10 passed |
| `python3 scratch/offline.py` | 62 log controls passed, 14 skipped |
| `cd src && python3 -u proofs/content-gate-gaps-mutations.py 'JSON drops' 'index of the commit' 'layer nested' 'ASCII letter'` | 4 of 29 mutations, 0 wrong |

The standard log selftest could not bind its loopback server. I ran the non-key cases through its case runner with the unused port-selection step disabled. No network access was used.

`bash scratch/recheck.sh` reruns the principal reproductions. The captured output is in `scratch/recheck.out`.

## Verdict

**Block.** The content gate still certifies commits containing unexcluded private material and can print a listed installation directory. The scoreboard can still assign one person's reading to another and clear a spending stop without a legitimate new balance reading. These are merge blockers.

**What I did not check:** The remaining 25 mutations, 14 key-related log controls, every documentation statement individually, the full unrelated selftest suite, concurrent filesystem changes, live provider or Keychain access, GitHub Actions, the original repository's unpublished history, Linux or Windows. Python 3.13.7 was used for the main review. Python 3.11 was used for the targeted recursion comparison.

END-OF-REVIEW