# Review brief: the repository `countersign`, before it is made public

You are an outside reviewer. The code and documents here were written with a model from another vendor. The repository is private today and is about to be made public. Your report will be published with it, word for word.

## What is in this folder

- `src/`: a clone of the repository at commit `6756b73`, branch `docs/before-public`.
- `pr8.diff`: the pull request under review. Documents only: `README.md`, `docs/GUIDE.md`, and a note above two review reports in `docs/reviews/`.
- `lint-change.diff`: an earlier change, already merged on 2026-12-27 as commit `c16c2e1`: `harnesslib/lint.py` with `docs/CONTRACTS.md` and `README.md`. No outside reviewer has read it.
- `lint-change-files.txt`: every file of that change, including its two new selftest cases under `src/fixtures/lint/`.

## Rules

- Change no file under `src/`. To experiment, copy what you need into a new folder beside it.
- No network is needed. Do not commit, push or install anything outside this folder.
- Python 3.11 or later is present. `python3 src/bin/harness --help` lists the commands. `python3 src/bin/harness selftest` takes about two minutes.

## Part 1: the pull request (`pr8.diff`)

1. Take each statement the diff adds to `README.md`. Check it against the repository. For each say: true, false, or cannot be checked from here, with the file and line you used.
2. Read `docs/GUIDE.md` §9 as a stranger would. Does anything in it contradict the rest of the guide, `docs/CONTRACTS.md`, `docs/COMMANDS.md` or the code? Does it say or imply that the tool does something it does not? Is anything a reader needs missing or unclear?
3. Are the notes added above the two review reports accurate?

## Part 2: the lint change (`lint-change.diff`)

4. Read the change in `harnesslib/lint.py` and its two new cases. What does lint now let through that it should refuse? What does it still refuse that it should let through? Try to build a work order that shows a fault, and run lint on it.
5. Do `docs/CONTRACTS.md` and `README.md` describe the new behaviour correctly?

## Part 3: the README as a first-time reader

6. Follow the README's "Try it" steps and read its State table. Say what a first-time reader would find false, misleading or not reproducible.

## The report

- Numbered findings, most serious first.
- For each: a severity (P0 to P3), whether you reproduced it or reasoned it, the file and line, what is wrong, and how you know.
- Then a short list of what you checked and found correct.
- If a part has no finding, say so in one line. Do not pad the report.

Write the report as your final message.
