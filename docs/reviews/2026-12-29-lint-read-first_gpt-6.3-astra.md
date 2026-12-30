> Brought over on 2026-12-30 from the private lab repository where this tool is developed, unchanged below this note. Fixes to the tool are made there first and then released here. In that repository the package sits under `harness/` and its documents under `docs/harness/`, and the commit ids are that repository's.

> The reviewer's final message, word for word. GPT-6.3 Astra at high effort, through `codex exec`, on 2026-12-29, 12:30 to 12:35 PST, 74,186 tokens, exit 0. It read this branch at `7228c76` (the change is `6bf246b`) in its worktree, with the brief `lint-read-first-checks_review-brief.md`, and left the worktree clean. Not yet answered.

## Review of `6bf246b`

**Two new false passes let a worker see permission to change a file that the order explicitly forbids.** I reproduced both with the CLI and checked the rendered Markdown against cmark-gfm 0.29.0.gfm.13.

## Findings

### 1. P1 — Literal comment openers hide visible, unowned paths

**Reproduced.** `harness/harnesslib/lint.py:229–234`

In the otherwise clean `001-alpha` order, I appended this to “You may change” after both owned paths.

````markdown
```html
<!--
```

- `package.json`
````

The renderer shows the example and then a separate `package.json` bullet. The header explicitly forbids `package.json`.

- Before — FAIL, `prose-not-in-owns`.
- After — PASS, zero warnings.

The scanner treats the literal opener inside the fence as an unclosed comment. I got the same result with the single line `` - \<!-- `package.json` --> ``. The renderer honors the escape and shows the path.

Both `<!-->` and `<!--->` followed by the bullet also reproduced the false pass. They satisfy the brief's literal scanning rule, but the renderer closes those comments immediately. That discrepancy matters.

### 2. P1 — An escaped backtick can conceal a real code span from lint

**Reproduced.** `harness/harnesslib/lint.py:235–259`

I appended this bullet to the same order.

```markdown
- \``package.json`
```

The renderer produces a literal backtick followed by `<code>package.json</code>`. The scanner takes the first two backticks as a double delimiter, finds no matching pair and discards the path.

Before, lint failed with `prose-not-in-owns`. After, it passed with zero warnings. This changes acceptance independently of either requested rule.

The reverse also happens. With `src/types.ts` required, this “Read first” bullet passes both versions even though the renderer puts the path entirely inside the comment.

```markdown
- \` <!-- ` `src/types.ts` -->
```

The escaped backtick fools the scanner into consuming the comment opener as part of a code span. Finding 7 remains reproducible in this form.

### 3. P2 — Comments can manufacture section boundaries

**Reproduced, pre-existing.** `harness/harnesslib/lint.py:172–182, 594–608`

After the owned paths, I added:

```markdown
<!--
## example
-->
- `package.json`
```

The renderer shows `package.json` under “You may change.” Both versions PASS. `parse_prose` starts a new section at the commented-out heading before `backticked_paths` sees the text.

I also opened a comment immediately before `## You may change` and closed it after both owned paths. Both versions passed although the entire section disappeared from the rendered order.

A fence inside a comment caused the opposite failure, with lint reporting subsequent visible sections as missing. Comment handling needs to agree with section recognition.

### 4. P2 — Four independent breakages survive every lint control

**Reproduced.** `harness/fixtures/lint/` and the `lint.py` lines below.

I made each change separately in a temporary copy of the whole harness. **Every mutated copy passed 138/138 controls.** I then exercised each defect with a separate order.

| Function and line | Breakage introduced | Result on the additional order |
|---|---|---|
| `backticked_paths:233` | Stop scanning after the first closed comment | An unowned `package.json` after `<!-- ok -->` passes |
| `good_read_first:265` | Remove the string type check | `read_first: [42]` produces a `TypeError` traceback |
| `check_read_first:437` | Reject only NUL, U+001F and DEL | A closed order with a tab in its path passes |
| `check_prose:606` | Skip the first `read_first` entry | An order omitting required `AGENTS.md` from prose passes |

The controls also leave empty entries, mixed valid and invalid lists, absolute paths, resumption after comments, and multiple or one-sided padding insufficiently protected.

### 5. P2 — The contract overstates which Markdown code spans lint recognizes

**Reproduced, pre-existing limitation.** `harness/harnesslib/lint.py:239–254`; `docs/harness/CONTRACTS.md:70`

This additional “You may change” bullet renders as `<code>package.json</code>`.

```markdown
- `
  package.json
  `
```

Both versions PASS. The equivalent “Read first” spelling of `src/types.ts` fails with `read-first-not-in-prose`. The scanner only recognizes single-line spans.

Conversely, this invisible Markdown reference definition satisfied the required `src/types.ts` in both versions.

```markdown
[old]: /path "`src/types.ts`"
```

The contract describes code spans generally. It should either specify the supported Markdown subset or the implementation should recognize these cases.

## Other differences and judgments

| Observation | Judgment |
|---|---|
| Double-backtick span containing ``a`b`` | Reproduced. Old lint rejected ownership of the actual filename. New lint passes and agrees with the renderer. A beneficial change outside A and B. |
| Required path embedded inside a larger double-backtick span | Reproduced. Old PASS becomes `read-first-not-in-prose`. Correct, since the whole span names something else. |
| Mixed `read_first: [null, "gone.ts"]` with `bad-read-first` lowered to warning | Reproduced. Old PASS becomes FAIL with `missing-read-first`. Checking the valid sibling is reasonable, although it changes acceptance beyond the requested rules. |
| Empty entry with `bad-read-first` lowered to warning | Reproduced. Old FAIL becomes PASS because the secondary prose error disappears. Reasonable treatment of an invalid entry. |
| U+0080–U+009F and U+2028 | Outside A's explicit range. Their appearance in diagnostics is an existing limitation. U+2028 also splits prose through `splitlines()`, so an otherwise matching path can fail D16. |
| Multiple or one-sided ASCII spaces | The scanner drops them all, as the brief instructs. The renderer can retain them. A deliberate normalization rule with consequences for filenames containing edge spaces. |
| Identical output over 539 real orders | Useful compatibility evidence from the checking session. It does not exercise the new comment or delimiter behavior. I did not repeat that corpus run. |

## Checks that passed

- **Rule A — no implementation finding.** Tested all 33 prohibited characters, empty strings and non-string values in all five statuses. Each bad entry produced exactly one `bad-read-first`. Text and JSON diagnostics contained no raw prohibited characters. Absolute paths continued to work.
- **Original finding 6.** A merged order with matching raw NUL in its prose passed before and failed correctly afterward. The open version previously emitted raw NUL with `missing-read-first`.
- **Original finding 7.** The ordinary commented-out path now fails, and the visibly padded path now passes. Ordinary multiline and unclosed comments behave as specified.
- **Negative controls — no false negative control.** All eight produced exactly the expected error and zero warnings. Correcting each individual fault made its entire project pass. The three positives passed. The NUL fixture catches the changed error reason, although its missing prose means it does not itself reproduce the original false PASS.
- **Baseline.** Current lint passed 138/138. With the previous `lint.py`, exactly the eleven new controls went wrong and the other 127 passed.
- **Contract.** Line 47 accurately describes A and the finished-order exemption. Line 70 describes the intended normalization but misses the limitations in findings 1–3 and 5.
- **Other callers — no finding.** The changed scanner has no callers outside these two prose checks. The worktree remains clean.

**Merge verdict — Fix findings 1 and 2 before merging, with regression controls covering those failures and the four gaps in finding 4. Track findings 3 and 5 as existing D16 defects.**