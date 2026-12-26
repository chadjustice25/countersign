# The last review before v0.1.0 of the contract, the guide and the content gate (2026-12-26)

The review is `2026-12-26-contract-and-guide_gpt-6.3-astra.md`, word for word: GPT-6.3 Astra at high effort, of `docs/contract-and-guide` at commit `8bd3adb`. Its verdict was **block**. The reviewed files were the same before and after, by checksum.

The rule for this round was set before it started: a fault that everyday use can meet is fixed; one that needs a contrived setup is listed as a known limit; there is no further round before the release. The reviewer was asked to say which each finding is, and those labels are used here unchanged. Its scripts were read, then run on a second copy (macOS, Python 3.13). **Every numbered finding reproduced.**

## Met in everyday use: fixed

| Finding | What was changed | Control |
|---|---|---|
| `config show content` prints exclusions, which can hold a private name | They are counted, not shown | `config/positive-content-exclude-hidden` |
| A dotless letter's capital is shown in a path | Letters are folded by way of their capital. Checked for every Unicode letter: its lower, upper and title case fold as it does. The selftest's own leak check looks at capitals too | `content/negative-upper-case-of-a-dotless-letter-in-a-shown-path` |
| A main checkout's hook cannot check a linked worktree with `--root` | An index in the git folder of the checkout the command was started in is that checkout's, and is set aside. One anywhere else is still an ERROR | `content/positive-index-of-the-checkout-it-was-started-in`, `content/error-index-elsewhere-started-in-another-checkout` |
| Merging another person's log lifts a spending stop in an older log | Another session's task record can add a doubt and never settles the charge alone. The balance is then unknown, and a metered call needs the person's go | `scoreboard/positive-balance-task-of-an-earlier-session-against-the-model`, `-and-no-model` |
| Metered spending past a plan's limit is not taken from the balance it spills to | `harness log attempt` writes the pool the plan spills to, and the scoreboard counts older records that way | `log/positive-attempt-metered-provider-of-a-plan-that-spills`, `scoreboard/positive-balance-spend-on-a-plan-that-spills` |
| In a registry with one provider left, an unknown charge is taken as that one's | "Not known" is kept apart from "any of them" | `scoreboard/positive-balance-provider-gone-and-one-left` |
| A model whose provider is misspelt in the registry is accepted | Refused, as a task record's already was | `log/error-attempt-metered-model-provider-unknown` |
| Sending a task to another model rewrites what the first one scored | An attempt is credited to the task record its own session had written by then, its type included | `scoreboard/positive-first-try-rerouted-after-an-attempt`, `-type-of-another-session` |
| Four statements in the documents are wrong or say too much | Corrected in `CONTRACTS.md` (a broken personal gate layer, what is looked for in a cited file, what the scoreboard prints without a registry) and `README.md` (lint's exceptions) | none: they are text |

Eleven of the twelve new controls fail on the code as it was reviewed. The twelfth guards the index fix against being too loose.

## Contrived: listed, not fixed

They are in `docs/KNOWN_LIMITS.md`: a hand-picked index with `GIT_DIR` set (two ways), a path a thousand folders deep, a term that looks like the tool's own numbering, one session split over two files, two people with one session ID, two reset times in one second, an unchecked `provider` beside a decision's cost, and amounts too large for a number. The first two were rated P1 for the content gate.

A tenth, a task record of the same second when the attempt names no model, was closed by the fix for merged logs.

## Decided here, not by the reviewer

A metered charge on a plan that does **not** spill stays on that plan. The reviewer suggested treating it as unknown. It can be the plan's own extra usage, and an existing control (`positive-balance-stop`) says so.

## Checks after the changes

- Selftest: 589 of 589 controls on Python 3.13 and 3.11, macOS.
- `proofs/content-gate-gaps-mutations.py`: 38 mutations, 0 wrong. `proofs/scoreboard-log-registry-mutations.py`: 29 mutations, 0 wrong.
- Secret-scan controls: 10 of 10. The reviewer's scripts again: each fixed finding now gives the right answer.

**No outside reviewer has read these changes.** That was the rule for this round.
