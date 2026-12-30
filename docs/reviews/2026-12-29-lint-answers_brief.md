> Brought over on 2026-12-30 from the private lab repository where this tool is developed, unchanged below this note. Fixes to the tool are made there first and then released here. In that repository the package sits under `harness/` and its documents under `docs/harness/`, and the commit ids are that repository's.

# Review brief: the answers to the two lint reviews (second reading)

You are an outside reviewer. Two changes to `harness/harnesslib/lint.py` were each read by a model of another vendor than its writer, and each review was answered by the coordinating session (Claude, a third vendor's model). **Nobody outside has read the two answers.** Models of Gemini's and of OpenAI's vendor each wrote one of the first changes and reviewed the other; neither wrote the answers, so either may read them. The folder you are in is a git worktree of the repository, on the branch `harness/lint-read-first-checks`, which holds both.

**Work within a budget.** Read the two diffs and the two verification files first. Run the whole selftest at most once. Spend your effort on parts 1 and 2.

## What to read

| | Status and Branch declarations | Read first, and "You may change" |
|---|---|---|
| The answer | `git diff cf5028f 848f8ca -- harness/harnesslib/lint.py docs/harness/CONTRACTS.md` | `git diff 848f8ca c98b6fc -- harness/harnesslib/lint.py docs/harness/CONTRACTS.md` (the whole change as it now stands: the writer's scanner is gone) |
| The review it answers | `docs/harness/reviews/lint-two-status-lines_gemini-4-carbon-high.md` | `docs/harness/reviews/lint-read-first-checks_gpt-6.3-astra-high.md` |
| What was done | `docs/harness/reviews/lint-two-status-lines_verification.md` | `docs/harness/reviews/lint-read-first-checks_verification.md` |
| Functions | `prose_fields` | `code_spans`, `shown_lines`, `good_read_first`, `check_read_first`, and their use in `check_prose` |

## Rules

- Change no file in this worktree but the one report file you are told to write. To experiment, copy a control's `project/` folder from `harness/fixtures/lint/` into a new folder under your temporary folder and run lint from inside the copy: `python3 <this worktree>/harness/bin/harness lint`. To try a breakage of `lint.py`, copy the whole `harness/` folder there and change the copy.
- Do not commit, push, switch branch or install anything. No network is needed.
- `python3 harness/bin/harness selftest lint` runs the lint group in under a minute.

## The two sentences lint has to keep true

1. **Every place before the first section where the order shows a Status or a Branch label in bold says what the header says.**
2. **Every path the header names can be seen in its section, and every path that can be seen in "You may change" is owned.**

Lint does not read Markdown as a renderer does. Each answer chose to fail closed instead: where it cannot be sure what a person sees, the order is refused. `docs/harness/CONTRACTS.md` (the bullet "JSON and prose agree (D16)" and the `read_first` row) says what lint reads and lists what it does not.

## What to do

1. **A false pass.** For each sentence, write an order that breaks it and that lint passes. For the second sentence the serious direction is a path a worker can see under "You may change" that is not owned, and a required path nobody can see that counts as named. Leave out what the contract already lists as not read, unless you can show that it is worse than the contract says.
2. **A false failure that matters.** An ordinary, well-formed order that lint now refuses and that the code before today passed (`git show origin/main:harness/harnesslib/lint.py`). Contrived ones are known and kept on purpose (the verification files say which); say if any of them is likely in real use.
3. **Each answered finding.** For the seven and the five: closed, partly closed, or not closed. One line each.
4. **Break it.** For `prose_fields`, `code_spans`, `shown_lines`, `good_read_first` and `check_read_first`: a breakage that every control in `harness/fixtures/lint/` lets through. Show each by making it in a copy and running `selftest lint` there.
5. **The contract.** Do the two changed places in `docs/harness/CONTRACTS.md` say what the code does, and is the list of what is not read complete?

## The report

Write the report to the file you were told to write (if you were told none, as your final message):

- Numbered findings, most serious first: a severity (P0 to P3), reproduced or reasoned, the file and line, what is wrong, and how you know (the order you wrote and what lint said).
- Then the two lists for part 3, and a short list of what you checked and found correct.
- If a part has no finding, say so in one line. Do not pad the report.
- End with one line for each of the two answers: merge as it is, or fix which findings first.
