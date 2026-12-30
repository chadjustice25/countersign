> Brought over on 2026-12-30 from the private lab repository where this tool is developed, unchanged below this note. Fixes to the tool are made there first and then released here. In that repository the package sits under `harness/` and its documents under `docs/harness/`, and the commit ids are that repository's.

# Review brief: lint checks every Status and Branch line of a work order

You are an outside reviewer. The change was written by a model from another vendor (Codex, `gpt-6.3-astra`) from the brief `docs/harness/reviews/lint-two-status-lines_brief.md`, and checked by the session that gave the brief. The folder you are in is a git worktree of the repository, on the branch `harness/lint-two-status-lines`.

## What to read

- The change: `git diff origin/main -- harness/harnesslib/lint.py docs/harness/CONTRACTS.md`
- The five new controls: `harness/fixtures/lint/negative-second-status-finished/`, `negative-second-status-same-line/`, `negative-second-branch/`, `negative-multiple-prose-mismatches/` and `positive-repeated-status/`.
- The writer's brief and its report, both in `docs/harness/reviews/` (`lint-two-status-lines_*`).

## Rules

- Change no file but your report. To experiment, copy a control's `project/` folder into a new folder under your temporary folder and run lint there: `python3 <this worktree>/harness/bin/harness lint --root <copy>`.
- Do not commit, push, switch branch or install anything. No network is needed.
- `python3 harness/bin/harness selftest lint` runs the lint group in under a minute.

## What to do

1. **The rule.** The brief says: every `**Status:**` and every `**Branch:**` declaration before the first section must match the header; a second one on the same line counts; two that both match are no fault; one finding for each that disagrees; nothing else changes. Does `prose_fields()` and its use do exactly that?
2. **Break it.** Write work orders that should fail and pass, or should pass and fail. Think of: a declaration inside the fenced header block, in a quotation or a list item before the first section, with odd spacing or no space after the marker, with the separator ` · ` inside a value, an empty value, a value in backticks, a Status line after the first `## ` heading.
3. **What changed for a single line.** The old code used one regular expression on each line; the new code splits the line at the marker. Find an order with one Status line and one Branch line that the old code and the new code judge differently. `git show origin/main:harness/harnesslib/lint.py` is the old code.
4. **The controls.** Is each negative control a real one, failing for the stated reason only? Is anything the rule says left without a control?
5. **The contract.** Does the changed sentence in `docs/harness/CONTRACTS.md` say what the code does?

## The report

Write it to `docs/harness/reviews/lint-two-status-lines_gemini-4-carbon-high.md`:

- Numbered findings, most serious first.
- For each: a severity (P0 to P3), whether you reproduced it or reasoned it, the file and line, what is wrong, and how you know (the order you wrote and what lint said).
- Then a short list of what you checked and found correct.
- If a part has no finding, say so in one line. Do not pad the report.
