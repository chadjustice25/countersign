> Brought over on 2026-12-30 from the private lab repository where this tool is developed, unchanged below this note. Fixes to the tool are made there first and then released here. In that repository the package sits under `harness/` and its documents under `docs/harness/`, and the commit ids are that repository's.

# Review brief: lint's read-first and prose code-span checks

You are an outside reviewer. The change was written by a model from another vendor (Gemini, `gemini-4-carbon-high`) from the brief `docs/harness/reviews/lint-read-first-checks_brief.md`, and checked by the session that gave the brief. It answers findings 6 and 7 of the review a model of your vendor made on 2026-12-28. The folder you are in is a git worktree of the repository, on the branch `harness/lint-read-first-checks`.

## What to read

- The change is the commit `6bf246b`: `git show 6bf246b -- harness/harnesslib/lint.py docs/harness/CONTRACTS.md`.
- The eleven new controls under `harness/fixtures/lint/`: `negative-read-first-nul-finished`, `negative-read-first-control-char`, `negative-read-first-del`, `negative-read-first-in-comment`, `negative-read-first-in-multiline-comment`, `negative-read-first-in-unclosed-comment`, `positive-read-first-padded-span`, `negative-owns-in-comment`, `positive-owns-padded-span`, `positive-prose-comment-not-in-owns`, `negative-prose-padded-not-in-owns`.
- The writer's brief and its report, both in `docs/harness/reviews/` (`lint-read-first-checks_*`).

## Rules

- Change no file in this worktree. To experiment, copy a control's `project/` folder into a new folder under your temporary folder and run lint from inside the copy: `python3 <this worktree>/harness/bin/harness lint`. To try a breakage of `lint.py`, copy the whole `harness/` folder there and change the copy.
- Do not commit, push, switch branch or install anything. No network is needed.
- `python3 harness/bin/harness selftest lint` runs the lint group in under a minute. `git show 6bf246b~1:harness/harnesslib/lint.py` is the code before the change.

## The rules the change was to build

**A.** Each `read_first` entry is a non-empty string with no control character (U+0000 to U+001F, and U+007F). Anything else is `bad-read-first`, whatever the order's status, and no raw control character reaches the output.

**B.** In "Read first" and "You may change" alike, text inside an HTML comment does not count (to the next `-->`, or to the end of the section), and a code span names its path with the spaces just inside its backticks dropped.

Nothing else about what lint accepts or refuses was to change.

## What to do

1. **The rules.** Does the code do exactly A and B? Repeat your reproductions of findings 6 and 7.
2. **What a person sees against what lint reads.** Finding 7 was a path a person could not see that lint counted. Look for the reverse too: text that a Markdown renderer shows and the new reader hides, or hides and shows. A path that the worker can read in "You may change" and lint does not hold against `owns` is the serious direction.
3. **What else changed.** `backticked_paths` was one regular expression on each line and is now a scanner; `check_read_first` used to stop at the first bad entry with one message. Find an order that the code before and the code after judge differently, apart from rules A and B. For each difference say whether it is a fault.
4. **Break it.** For `backticked_paths`, `good_read_first`, `check_read_first` and the read-first part of `check_prose`: find a breakage of the code that all the controls in `harness/fixtures/lint/` let through. Show each by making it in a copy and running `selftest lint` there.
5. **The controls.** Is each negative control a real one, failing for the stated reason only? Is anything rules A and B say left without a control?
6. **The contract.** Do the two changed sentences in `docs/harness/CONTRACTS.md` say what the code does?

## What the checking session saw and left for you to judge

These are observations, not findings. Say of each whether it matters, and do not stop at them.

- `<!-->` and `<!--->` hide everything up to the next `-->`, or the rest of the section.
- A line holding `<!--` inside a fenced code block hides what follows it.
- A character from U+0080 to U+009F, or U+2028, in a `read_first` entry is accepted and printed as it is.
- Runs of two backticks are now paired by their length: ``` ``a`b`` ``` names ``a`b``, where the old code named something else.
- Over 539 real work orders in 20 checkouts of five projects, lint before and lint after print the same output, byte for byte. None of them holds an HTML comment or a double backtick in either section, so that says nothing about those two.

## The report

Write the report as your final message:

- Numbered findings, most serious first.
- For each: a severity (P0 to P3), whether you reproduced it or reasoned it, the file and line, what is wrong, and how you know (the order you wrote and what lint said).
- Then a short list of what you checked and found correct.
- If a part has no finding, say so in one line. Do not pad the report.
- End with one line: merge as it is, or fix which findings first.
