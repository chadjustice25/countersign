# Outside review

**Block. The staged-exclusion finding remains open.** I obtained false PASS results and committed the private term without its exclusion. I also found a new way for the staged-config reader to print a listed private name.

All 123 content controls passed on Python 3.11 and 3.13. All 20 supplied mutations passed their proof.

## Earlier findings

| Earlier finding | Assessment |
|---|---|
| Unstaged exclusion hides a staged term | **Open.** The original reproduction is fixed, but three paths around the check remain. |
| Masking discards a second file's finding | **Count fixed.** Both hits survive in text and JSON. Their displayed locations remain indistinguishable. |
| Case-sensitive masking disagrees with leak checker | **Partly closed.** ASCII works. Unicode case variants still disagree. |
| Missing encoding controls | **Closed.** Both independent mutations turn the intended controls red. |
| Incomplete history specification | **Closed.** I verified the stated KOI8 variants, SHA-256 refusal and ref names outside a range. |

## Findings

### P1 — An unstaged harness policy beside a nested root still counts

`src/harnesslib/content.py:375–395,771–777`

`staged_exclude` decides whether the harness policy belongs to the repository by comparing its path with the requested root. A policy above that root can belong to the very same checkout.

I put the harness in `tools/` and the project in `app/`. An unstaged edit to the harness policy changed FAIL to PASS. No environment override was needed.

```console
$ python3 scratch/policy2.py
A  app/draft.txt
 M tools/harnesslib/policy/content.json
PASS content: 1 file(s), 1 excluded, 1 term(s), 0 hits
PASS content: 1 file(s), 1 excluded, 1 commit(s), 1 term(s), 0 hits
HEAD:tools/harnesslib/policy/content.json {"exclude":[]}
HEAD:app/draft.txt flint-orchid
```

The last two lines are from the resulting commit.

**Smallest fix:** Determine repository membership relative to `checkout_root(root)`. Read every policy belonging to that checkout from its index. Under the stated next-commit rule, require externally supplied exclusions to appear in the staged project configuration too.

### P1 — A partial commit checks the wrong index

`src/harnesslib/content.py:103–105,112–119,389,771–778`

Git supplies a temporary index to a pre-commit hook during `git commit --only`. The command removes `GIT_INDEX_FILE` and checks the ordinary index instead.

I staged an exclusion and a private file, then committed only the file. The hook printed its actual staged configuration and file before running `content check --history`.

```console
$ python3 scratch/partial.py
pre-commit:
{"exclude":[]}
flint-orchid
PASS content: 2 file(s), 1 excluded, 1 commit(s), 1 term(s), 0 hits
commit exit: 0
HEAD config: {"exclude":[]}
HEAD draft: flint-orchid
```

This behavior predates the fix. It defeats the new guarantee about the next commit.

**Smallest fix:** Refuse to certify exclusions when a commit hook is using a different index for this checkout, or explicitly support that index for both the configuration and file reads. Preserve the protection against unrelated Git environment settings.

### P1 — The staged reader accepts configurations that the normal loader rejects

`src/harnesslib/content.py:389–396,754–778`; `src/harnesslib/config.py:216–236,257–263`

The new reader accepts a blob containing an `exclude` list without checking its Git mode, duplicate keys or committed terms.

I staged three different configurations, leaving a valid regular file on disk. Each authorized an exclusion. Restoring the staged version to disk immediately exposed the corresponding configuration fault.

```console
$ python3 scratch/layers.py
staged draft: flint-orchid
link 120000 {"exclude":["draft.txt"]}
PASS content: 2 file(s), 1 excluded, 1 commit(s), 1 term(s), 0 hits
restored: [layer-link]
duplicate 100644 {"exclude":[],"exclude":["draft.txt"]}
PASS content: 2 file(s), 1 excluded, 1 commit(s), 1 term(s), 0 hits
restored: [key-twice]
terms 100644 {"exclude": ["*.txt", ".harness/content.json"], "terms": ["flint-orchid"]}
PASS content: 1 file(s), 3 excluded, 1 commit(s), 1 term(s), 0 hits
restored: [committed-terms]
```

The third case would publish the private list itself.

**Smallest fix:** Require a regular stage-zero file. Share the existing duplicate-key and configuration validation with the staged reader. Check staged committed terms before applying any exclusion.

### P1 — The new staged reader can print a private installation path

`src/harnesslib/content.py:390–393`

On Python 3.11, deeply nested staged JSON raises `RecursionError`, which the new `except ValueError` misses. The traceback prints the harness installation path, including a listed private directory name. `--json` produces no JSON.

I installed a scratch copy under the made-up listed name `ivory-brook`, staged a deeply nested configuration and left a valid configuration on disk. The probe extracts the relevant traceback lines.

```console
$ python3.11 scratch/deep.py
exit 1 stdout empty
ivory-brook/harnesslib/content.py", line 391, in staged_exclude
RecursionError: maximum recursion depth exceeded while decoding a JSON array from a unicode string
```

This is a regression introduced by the fix. The same probe on Python 3.13 returned a normal ERROR.

**Smallest fix:** Catch `RecursionError` alongside `ValueError` and return a sanitized configuration ERROR without including the exception text.

### P2 — Unicode case variants still fail the leak checker

`src/harnesslib/content.py:218–223`; `src/harnesslib/selftest.py:905`

The masking expression operates on bytes, so `re.IGNORECASE` folds ASCII only. The leak checker uses Unicode lowercase.

With `Élandor` marked word-only and case-sensitive, a finding for a second term prints the lowercase variant.

```console
$ python3 scratch/mask.py unicode
error xélandor.txt:1: term 2 [private-term]
FAIL content: 1 hit(s) of 1 term(s) in 1 place(s), in 1 file(s): private-term x1
[{'id': 'private-term', 'where': 'xélandor.txt', 'line': 1, 'term': 2}]
["the text output holds string 1 of the case's private ones", "the --json output holds string 1 of the case's private ones"]
```

The documented ASCII finding rule works. The discrepancy concerns display masking.

**Smallest fix:** Apply Unicode case-insensitive matching when covering displayed locations, keeping the existing finding expression. Add a non-ASCII case variant to the control.

### P3 — Colliding locations remain indistinguishable, and the JSON control is incomplete

`src/harnesslib/content.py:232–237,465,796`; `src/fixtures/content/negative-two-paths-shown-alike/expect.json:3–6`

The internal identity fixes the lost hit. Users still cannot distinguish the two locations in either output.

```console
$ python3 scratch/mask.py places
error X<term 1>.txt:1: term 2 [private-term]
error X<term 1>.txt:1: term 2 [private-term]
FAIL content: 2 hit(s) of 1 term(s) in 2 place(s), in 2 file(s): private-term x2
[{'id': 'private-term', 'where': 'X<term 1>.txt', 'line': 1, 'term': 2}, {'id': 'private-term', 'where': 'X<term 1>.txt', 'line': 1, 'term': 2}]
[]
```

I independently mutated only JSON serialization to discard the second colliding hit.

```console
$ python3 scratch/jsonproof.py
deduplicate only JSON by display: 0 red of 123 []
```

**Smallest fix:** Give colliding displayed locations distinct, deterministic numbers. Assert both JSON entries in the control.

## Ordinary use

`python3 scratch/ordinary.py` exercised both text and JSON.

| Situation | Result |
|---|---|
| Root below checkout top, staged project exclusion | PASS |
| Untracked configuration or staged deletion | Correct ERROR |
| Unstaged change to notes only | PASS |
| Exclusion removed on disk | Correct FAIL |
| Linked worktree, independent indexes | Correct PASS and ERROR |
| `core.autocrlf=true`, CRLF configuration | PASS |
| Merge conflict in another file | Correct FAIL on private staged side |
| Merge resolved and staged | PASS |
| Configuration itself unmerged | Correct ERROR until staged |
| No project configuration | PASS |
| No personal terms | Existing `[no-terms]` ERROR |
| Folder outside Git | PASS |

**No inappropriate `[exclude-not-staged]` ERROR in those cases.** The nested-root problem runs in the quiet direction.

## Controls and mutations

```console
$ python3 src/bin/harness selftest content | tail -1
PASS selftest: 123 control(s), each with its verdict and exact reason; hook adapter agreed with the CLI on 0
$ python3.11 src/bin/harness selftest content | tail -1
PASS selftest: 123 control(s), each with its verdict and exact reason; hook adapter agreed with the CLI on 0
$ cd src && python3 -u proofs/content-gate-gaps-mutations.py --show
```

The proof finished with:

```text
PASS content-gate-gaps mutation proof: 20 mutation(s), 0 wrong
```

All seven new controls exercise their named scenarios. All six new mutations break their stated behavior and turn exactly the expected controls red. The independent tag-decoding and stored-byte mutations are effective. The remaining coverage weaknesses are the cases above.

## Specification and regressions

The history amendments at `content.py:44–53` agree with the behavior I tested using `python3 scratch/limits.py`.

The staging promise at lines 19–23 remains too broad. The code trusts some disk-only policies and ignores the index used by partial commits. Lines 7–10 also overstate the protection against printed private names.

I reconstructed the earlier `content.py` by reversing `fixes.diff` in `scratch/` and verified its Git object name against the diff. The false passes and Unicode disagreement predate these fixes. The uncaught staged-JSON traceback is new. I found no new false PASS in the comparisons I ran.

## Verdict

**Block.** The command still certifies commits that contain a listed term without a valid committed exclusion. Fix the staged-layer validation, checkout boundary, partial-commit handling and traceback disclosure before merging.

**Not checked:** Linux, Windows, network-backed repositories, concurrent index changes, performance, or the unrelated harness suites. I confined the review to the fixes and their interactions. All review scripts and modified copies are under `scratch/`. Nothing under `src/` was changed.

END-OF-REVIEW