# The review of the contract, the guide and the secret scan: what has been checked (2026-12-23)

The review is `2026-12-23-contract-and-guide_gpt-6.3-astra.md`, word for word. It read the branch at commit `ea5e1d7` and blocked it. The reviewed files were the same before and after, by checksum.

The reviewer's scripts were read, then run on a second copy (macOS, Python 3.13.7). **All four numbered findings reproduced**, and the rest of the output matched the report except for a few lines in three scripts, which were not looked into.

## The four numbered findings: fixed in the code

| Finding | What was changed | Control |
|---|---|---|
| 1. The secret scan does not look at what a merge commit itself adds | It scans merges against their first parent, over the whole history. A shallow clone, a failed listing and a repository with no commit are an ERROR; they used to read as a clean scan. Every push is scanned to the end. | `negative-key-in-merge`, `error-shallow`, `error-no-commit` in `scripts/ci/secret-scan-controls.sh` |
| 2. The scoreboard mixes the plans and balances of two people who share a log, and the guide says it does not | Each person gets their own lines, from their own readings and overrides. The guide now says what others can see. | `scoreboard/positive-two-people`, `log/negative-override-reset-of-another-person` |
| 3. A later session that logs the same task under another provider lifts a spending stop | An attempt is billed to the provider it names, else to the task record its own session had written by then. Only when that session wrote none are others read, and if they disagree the balance is unknown. | three under `scoreboard/positive-balance-task-` |
| 4. `registry sync` overwrites a hand-written lane file it cannot read | It is an ERROR, before anything is written. | three under `registry/`: `error-sync-cannot-read-file`, `error-sync-cannot-read-folder`, `negative-sync-conflict-not-utf-8` |

Ten deliberate breakages of these fixes were each caught by a control. The old secret scan fails its three new controls.

## The rest, about forty differences: the documents were corrected

`docs/CONTRACTS.md`, `docs/GUIDE.md`, `docs/COMMANDS.md` and `README.md` now say what the tool does. Where a rule is the author's or the orchestrator's to keep, the contract says no command enforces it (§3.4 lists this for the log). Code that could do more is logged as an issue, not changed here.

- The guide has a first run (§2) that starts from an empty folder. Its text was extracted and run as written, in bash and in zsh.
- The contract's smallest research record validates.
- Thirty statements about citations, the log, exit codes and unreadable settings were run against the tool.

Selftest: 557 of 557 controls on Python 3.13 and 3.11, macOS.

## Not done

- The corrections were written from the report and the code by the same model that wrote the documents. **No outside reviewer has read the corrected documents or these fixes.**
- The hook's two example files in the guide (§6) were not run inside Claude Code.
