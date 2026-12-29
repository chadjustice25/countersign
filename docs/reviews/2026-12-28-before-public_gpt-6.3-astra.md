# Outside review of countersign before publication

Reviewed `6756b73`, including the documentation changes in PR #8 and the lint change in `c16c2e1`.

**Recommendation: correct the packaging guarantee and the review-history claims before publication.** The ordinary installation worked. I also built an incomplete package whose selftest passed.

## Findings

### 1. P1 — A build can silently package an untracked file or omit an entire group of controls

**Reproduced.** `README.md:42`, `setup.py:34–47,59–73`, `harnesslib/selftest.py:1366–1389`, `docs/KNOWN_LIMITS.md:21`.

The README promises that a build from a clone stops when a file in `fixtures/` is untracked or a tracked file is missing. Two exceptions remain.

- I added `fixtures/untracked.txt` to a copy of the clone. With Git available, the build refused it. With Git absent from `PATH`, the build succeeded and I found the file in the wheel's controls archive. `git_names()` catches `OSError` and returns an empty list.
- I made a sparse checkout containing every control group except `lint`. Git still listed 677 tracked paths under `fixtures/lint/`, but `git ls-files --deleted` reported none. The wheel built successfully. Its installed `harness selftest` exited 0 with **562 controls**, missing all 92 lint cases. `harness selftest lint` correctly reported that the group did not exist.

The archive checks establish that its contents agree with its manifest. They cannot establish that the build included everything the repository tracks.

The first fault was raised explicitly in `docs/reviews/2026-12-26-installed-copy-second_gemini-4-carbon-high.md:7–12`. The fix handles Git returning an error but misses Git failing to start.

### 2. P2 — The README overstates the evidence for the last fixes

**Reasoned from the records and reproduced in part.** `README.md:63–67`.

The two final verification files report their own branches' checks and lack of a further review. Neither records the December 27 lint change. The installed-copy verification also distinguishes the selftest's four new controls from the separate installation proof. The new controls do not exercise the build's Git inventory check.

There is a further change to the installation proof itself in `54dfaf8`, after that verification, at `proofs/installed-copy.py:132–135`.

The added README statements break down as follows.

| Statement | Verdict | Evidence |
|---|---|---|
| The last fixes had no outside review | Cannot be checked from here independently | `docs/reviews/2026-12-26-contract-and-guide_verification.md:39` and `2026-12-26-installed-copy-second_verification.md:29` explicitly report this for their respective changes. |
| The December 26 fixes were checked by the selftest and new cases | True for the reported selftest runs. False if intended to cover every fix | Contract verification lines 11–21 and 33–37. Installed-copy second verification lines 21–27. The build checks are in `proofs/installed-copy.py:101–162`. |
| The December 27 lint change has two new cases and passes selftest | True | `fixtures/lint/positive-read-first-gone-finished/expect.json:1–4` and `negative-missing-read-first-in-review/expect.json:1–4`. I ran both complete suites. |
| No other vendor's model read the lint change | Cannot be checked from here | The commit records its authors and changes. There is no corresponding review record. |
| The December 26 verification files establish the above for each branch | False as a reference covering the lint change | The two final files report 589 and 652 controls respectively, at lines 35 and 23. Both predate the lint change. |
| Most earlier records remain in the private lab repository | Cannot be checked from here | `docs/CONTRACTS.md:3–7` describes material left there. The private inventory is unavailable. |
| The listed outside reviews and accounts of what was done are present | True | The December 17 packaging verification, lines 3–19, the December 23 contract and content-gate verifications, and the December 26 verifications contain the reports' dispositions. |
| The reports reproduce the original replies word for word | Cannot be checked from here independently | The records assert this, including `2026-12-17-packaging_gpt-6.3-astra.md:9`. I could compare the two newly annotated reports with their previous committed versions. Both bodies are unchanged. |

Date the no-review statement and identify the commits it covers. Publication of this report will itself change the review status of the lint change.

### 3. P2 — A contradictory work order can acquire the finished-order exemption

**Reproduced.** `harnesslib/lint.py:213–218,351–361,475–478`, `docs/CONTRACTS.md:48,73`.

I copied the new positive fixture's `001-alpha.md`, substituted its gate path, retained the missing `src/prototype.ts` and the merged header, and added a second status line before the header.

```markdown
**Status:** merged · **Assignee:** Alex (claude-code) · **Branch:** `task/001-alpha`
**Status:** open
```

Running `harness lint --root <project> <order>` gave:

```text
PASS lint: 1 spec(s), 0 warning(s)
```

The code before `c16c2e1` failed the same order with `missing-read-first`.

`prose_field()` returns the first matching line. The later contradiction is invisible. The new exemption then removes the remaining error. A single conflicting status line is correctly refused.

Reject multiple conflicting status declarations. Add a finished-order control for this case.

### 4. P2 — The guide leaves the private review data's destination and timing unresolved

**Reasoned and reproduced in part.** `docs/GUIDE.md:170,175,281,301,309–312,326–332`, `docs/CONTRACTS.md:170–174,181`, `harnesslib/log.py:630–645,676–708`.

Section 9 requires a store the lead can read but permits a browser-only save status. It gives no way to transfer browser-only marks to the lead.

It also tells the reader to copy the marks into the project and name the file in the task record's notes. The task record has already been written before the first attempt. The verdict comes after the gate passes. The log only appends.

I appended the guide's task record, then appended it again with `--notes verdict.json`. Both records remained. Validation passed with no warnings. A review record with the same notes also passed.

Specify the marks file's location and visibility, how browser-only marks are exported, and when its path is recorded. A predetermined path in the original task record or a reference in the later review record would work. Explain whether the marks themselves should enter Git. The guide already warns that committed logs are visible to everyone with repository access.

### 5. P2 — The State table conflates the release and the current branch

**Reproduced.** `README.md:31,38,46–55`, `pyproject.toml:5–7`.

The `v0.1.0` tag points to `627a27b`. It has 652 controls. The reviewed branch has 654 and different lint behaviour. Both build as `countersign==0.1.0`.

I installed both revisions using `uv tool install .`. The tagged installation ran 90 lint controls and the current installation ran 92.

The current counts are correct for the reviewed branch. A reader checking out the named release cannot reproduce them. Give the State table a commit or distinguish the released and current counts.

### 6. P3 — A finished order's `read_first` list can contain an impossible path

**Reproduced.** `harnesslib/lint.py:351–361,469–474`.

A merged order with a `read_first` string containing an embedded NUL, encoded as `\u0000` in JSON and present literally in the corresponding prose, passed without warnings. The previous code refused it.

The retained shape check requires nonempty strings. It does not establish that they could ever have been filesystem paths. An embedded NUL is different from a formerly valid file that has since disappeared.

The converse matters for interpreting the change. A finished order whose gate has disappeared still fails with `gate-missing` (`lint.py:363–382`). That is consistent with `CONTRACTS.md:49,70`. If finished orders are intended as permanent historical records, retired gates remain an obstacle to linting them.

### 7. P3 — The prose check can accept an invisible path and reject a visible one

**Reproduced.** `harnesslib/lint.py:469–474`, `docs/CONTRACTS.md:73`.

In the merged fixture, replacing the required reading bullet with this comment still passed:

```markdown
<!-- `src/prototype.ts` -->
```

An open order naming the existing `src/types.ts` failed with `read-first-not-in-prose` when the Markdown code span was written with one space inside each delimiter, `` ` src/types.ts ` ``. That span renders as the required path.

The check searches raw text for a literal substring. Both behaviours predate the change, although the new exemption lets the commented-out missing file pass.

### 8. P3 — The second review's new link note is inaccurate

**Reproduced.** `docs/reviews/2026-12-26-installed-copy-second_gemini-4-carbon-high.md:1,3,10,20,55,84`.

Five of its 105 links have no `src/` component. They point to `fixes.diff`, `WHAT-WAS-CHANGED.md` or `EARLIER-REPORT.md`.

All 45 links in the first report and the other 100 in the second have repository paths that exist. Their line numbers describe the reviewed revisions, `3647101` and `57965b1`, respectively. Name those revisions in the notes.

Both corresponding verification files also say at line 3 that the reviewer “read and ran nothing.” The reports explicitly describe source inspection and distinguish it from executing code.

### 9. P3 — Two small omissions in “Try it”

**Reproduced.** `README.md:9,31,38–39`, `harnesslib/selftest.py:1287–1296,1356–1362`, `harnesslib/content.py:95–96`.

- The full selftest needs permission to bind a loopback port. My first run exited 3 when that was blocked. It passed with local binding permitted. No external connection was needed.
- `harness config show` does not print every setting's value. It deliberately counts content exclusions as well as private terms, and omits notes. I confirmed this with a project exclusion and a personal term.

### 10. P3 — The README still oversimplifies shared ownership

**Reproduced.** `README.md:15`, `harnesslib/lint.py:511–523`, `docs/CONTRACTS.md:76`.

Plain lint ignores finished orders when checking shared owners. It also warns about two open orders sharing a file even with `checks.shared-owner` set to `off`. With `--parallel`, that setting suppresses the error and finished orders count too.

The contract describes the distinction correctly. The README does not mention the new `read_first` exemption at all.

## What checked out

- **Lint's intended change.** With the same missing file, `open`, `in progress` and `in review` failed. `merged` and `closed` passed. Invalid list shapes, empty entries, missing prose references and a single mismatched status still failed. `docs/CONTRACTS.md:48` accurately states the existence rule. Both new controls passed.
- **The guide's feature boundary.** Section 9 correctly presents a working practice. There is no dedicated page command, visual-verdict record or enforced wait for approval (`harnesslib/cli.py:7–18`, `harnesslib/rules/evidence-log.json:101–105,211–219`). Free-text notes are supported on every record. The unpublished map counts cannot be independently checked.
- **Ordinary installation and State results.** On macOS, checkout selftests passed all 654 cases on Python 3.11.17 and 3.13.7. Both complete `proofs/installed-copy.py` runs passed with identical archives and verdicts. The independently installed uv copy also passed 654. Exactly twelve cases lack `reason_contains`.
- **Other checks.** All 55 archive mutations were caught. The pinned gitleaks 8.30.1 scan reported no findings across the 35 available commits, and all ten scan controls passed.
- **CI configuration.** `.github/workflows/ci.yml:7–64` and `secret-scan.yml:7–28` configure the stated Linux jobs and push triggers. Live GitHub results, the public clone address and Windows behaviour were not checked. The review used local copies and cached build dependencies.

No files under the supplied `src/` were changed.