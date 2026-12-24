# The review of the contract, the guide and the secret scan: what has been checked (2026-12-23)

The review is `2026-12-23-contract-and-guide_gpt-6.3-astra.md`, word for word. It read the branch at commit `ea5e1d7` and blocked it. The reviewed files were the same before and after, by checksum.

**Nothing has been changed yet.** The reviewer's scripts for its four numbered findings were read, then run on a second copy (macOS, Python 3.13.7). All four reproduced:

| Finding | Where the fault is |
|---|---|
| 1. The secret scan does not look at what a merge commit itself adds | `scripts/ci/secret-scan.sh`, on this branch |
| 2. The scoreboard mixes the plans and balances of two people who share a log, and the guide says it does not | `docs/GUIDE.md` on this branch; the behaviour is in `harnesslib/scoreboard.py`, on `main` too |
| 3. A later session that logs the same task under another provider takes earlier spending off the first provider's balance, and so lifts a spending stop | `harnesslib/scoreboard.py`, on `main` too |
| 4. `registry sync` overwrites a hand-written lane file that it can write and cannot read | `harnesslib/registry.py`, on `main` too |

The same run reproduced one more: the secret scan says "full history" of a shallow clone and of a repository with no commit.

For finding 1, this repository's own history was scanned with merge changes included: 16 commits, none of them a merge, no leaks.

## Not checked

- **The rest of the report**, about forty differences between the documents and the code, has not been run again here. Its ranged-history finding describes `main`; `fix/content-gate-gaps` already has a control for that case.
