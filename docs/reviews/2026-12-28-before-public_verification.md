# The review before publication: what held, and what was changed (2026-12-28)

The review is `2026-12-28-before-public_gpt-6.3-astra.md`, word for word: GPT-6.3 Astra at high effort, through `codex exec`, of the branch `docs/before-public` at commit `6756b73`, with the lint change of 2026-12-27 (`c16c2e1`). The brief it was given is `2026-12-28-before-public_brief.md`, unchanged. Its recommendation was to **correct the packaging guarantee and the review-history claims before publication**.

- **Run:** 2026-12-28, 22:41 to 22:49 PST, 150,920 tokens, exit 0.
- **What it was given:** a clone of the repository at `6756b73` in a folder outside it, the pull request's diff, and the diff of the lint change.
- **What it left:** the clone was unchanged afterwards (`git status` clean, HEAD still `6756b73`). Its lint probe script is kept in `2026-12-28-before-public_probes/`.

The rule was the one set for the rounds of 2026-12-26: a fault that everyday use can meet is fixed; one that needs an unusual setup is listed as a known limit. The session applied the rule, and the author approved its sorting the same day, with the fixes to come first after publication. Every finding was checked against the files before anything was changed. **All ten hold.**

## What was done about each finding

| # | Finding | How it was checked | What was done |
|---|---|---|---|
| 1 | A build can pack an untracked file, or leave out a whole group of controls | Both reproduced. With no `git` on the `PATH`, a wheel was built from a clone with a stray `fixtures/untracked.txt`, and the file is in the archive's manifest. From a sparse checkout without `fixtures/lint`, the installed `harness selftest` passed on 562 controls | Not fixed in code. The README's promise now says when it holds, and both cases are in `docs/KNOWN_LIMITS.md` |
| 2 | The README overstates the evidence for the last fixes | Read against the two verification files of 2026-12-26 and the history | The paragraph is rewritten: what was not sent to a reviewer, and what this review read |
| 3 | A second, contradicting Status line gives an open order the finished-order exemption | Reproduced: the order passes at `6756b73` and fails with `missing-read-first` at `627a27b` | Not fixed in code. Listed in `docs/KNOWN_LIMITS.md` |
| 4 | The guide's §9 leaves open where the marks go and when their path is recorded | Read against the guide and the log's rules | §9 now says which record's notes name the file, that a browser-only page needs a way to copy the marks out, and that the project decides whether the file is committed |
| 5 | The State table mixes the tag and the current branch | The tag `v0.1.0` is `627a27b`, with 652 cases; `main` has 654 | The State section now says which its numbers are for, and gives the tag's count |
| 6 | A read-first entry that could never be a path passes in a finished order | Confirmed in `harnesslib/lint.py`: the shape check asks only for non-empty strings | Not fixed in code. Listed, with the reviewer's note that a finished order whose gate is gone still fails |
| 7 | The prose check accepts a path in a comment and refuses one with spaces inside its backticks | Confirmed in `harnesslib/lint.py`: a search of the raw text. Older than the lint change | Not fixed in code. Listed |
| 8 | The note added above the second Gemini report is inaccurate | Counted: 105 links, 5 without `src/` | Both notes corrected, and each names the commit its line numbers belong to. The two verification files of 2026-12-26 said the reviewer "read and ran nothing"; they now say it read the files and ran nothing |
| 9 | Two omissions in "Try it" | Confirmed in `harnesslib/selftest.py` (`loopback_blocked`) and by running `harness config show` | The README names the loopback port, and says exclusions are counted like terms |
| 10 | The README simplifies shared ownership and omits the read-first exemption | Read against `docs/CONTRACTS.md` and `harnesslib/lint.py` | The lint row of the README's table is rewritten |

## Listed, not fixed

Findings 1, 3, 6 and 7 are faults in code. Each needs an unusual setup: a clone built where git cannot be started, a sparse checkout, a work order with two Status lines, a path that could not exist, a path hidden in a comment. They are in `docs/KNOWN_LIMITS.md`. The fixes are the next work on the tool, finding 1 first. A change to lint is made in the lab's copy of the tool first and reaches this repository in a later release.

## Checks after the changes

- The changes are documents. No code, test case or setting changed.
- Private terms: 0 hits in the tree.
- Selftest on the branch before these changes: 654 of 654 on macOS with Python 3.13, from a fresh clone and from a fresh install.

**No outside reviewer has read these changes.**
