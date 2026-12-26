# The review of both branches together: what held, and what was changed (2026-12-23)

The review is `2026-12-23-both-branches_gpt-6.3-astra.md`, word for word. It read `docs/contract-and-guide` at commit `a3abbf8`, which held the content-gate fixes too, and **blocked** both. The reviewed files were the same before and after, by checksum.

The reviewer's scripts were run on a second copy first (macOS, Python 3.13). **Every numbered finding with a script reproduced.** They were run again after the changes: each false PASS is now an ERROR, and each wrong number is right or "unknown".

It also confirmed two of the earlier serious fixes (secrets added by a merge; files `registry sync` cannot read) and that the guide's first run works.

## Content gate

| Finding | What was changed | Control |
|---|---|---|
| P1: a folder staged under the name of the settings file counts as that file | The staged path must be exactly that path | `error-exclude-staged-under-a-folder-of-that-name` |
| P1: a commit made from an index kept elsewhere is certified from the usual one | An ERROR, `[index-elsewhere]`, unless `GIT_DIR` says the setting is another repository's | `error-index-elsewhere`; `negative-git-environment` still passes |
| P1: deeply nested objects end in a traceback that prints the installation path | One limit, 100 levels, checked where every settings file is read, before anything that recurses | `error-project-layer-objects-nested-too-deeply` |
| P2: covering and the leak check disagree on some letters | Both sides are folded letter by letter. Checked for every Unicode letter: its lower case folds as it does | `negative-lower-case-of-two-characters-in-a-shown-path`, and the accented control now has both cases |
| P3: a place's number can repeat a file's name | The number is marked until no other place has that name | `negative-place-number-already-in-a-name` |

## Scoreboard and log

| Finding | What was changed | Control |
|---|---|---|
| P1: a task record written later still moves money already spent | `harness log attempt` writes the provider with every metered attempt. For records without one, only what was in the logs by then is read | `positive-balance-task-written-only-after-the-spend`, `-task-of-the-same-second`; two for the log |
| P1: a balance in a review record lifts a stop | Readings count only in record types whose rules check them | `positive-reading-in-another-kind-of-record` |
| P1: two people with one session ID share a session | A session is a person and an ID | `positive-two-people-one-session-id` |
| P1: spending in the reading's own second is not seen | It counts, unless the same log holds it before the reading | `positive-balance-spend-in-the-same-second`, `-spend-just-before-the-reading` |
| P2: names missing from active overrides and from a lone balance | When there is more than one person in the logs, every line has a name, and a balance nobody read is unknown | `positive-two-people-one-balance` |
| P2: a crash on a valid log | Same change as for readings in other records | same control |
| P2: times compared as text | Compared as moments | `positive-override-reset-of-the-latest-moment` |
| P2: metered spending with a misspelt provider, or none, counts as nothing | `harness log attempt` refuses it; in older records it makes the balance unknown | `error-attempt-metered-task-provider-unknown`, `-no-provider`; `positive-balance-provider-not-in-the-registry` |

One fault the review did not name was found beside these and fixed: a decision's cost was read from a field no rule mentions, so its spending was never counted (`positive-balance-spend-of-a-decision`).

One earlier control, `positive-balance-task-records-disagree`, had expected the fault: its task records were written after the attempt. They now come before it.

## Documents

Corrected: which routing passes lint, `spec_version: true`, what `checks` can lower, that the gate's settings are read from disk and not from a commit, how a citation without a commit is read, what counts as not text, the count of breakages, and the two paragraphs on `GIT_INDEX_FILE`.

## Checks after the changes

- Selftest: 577 of 577 controls on Python 3.13 and 3.11, macOS.
- `proofs/content-gate-gaps-mutations.py`: 35 mutations, 0 wrong. `proofs/scoreboard-log-registry-mutations.py`, new: 23 mutations, 0 wrong.
- Secret-scan controls: 10 of 10. The guide's first run, in bash and in zsh.

## Not done

- When two people carry the same session ID and one is the session running the command, both open sessions read as "current".
- **No outside reviewer has read these changes.** All three rounds on this content-gate work have found something serious, so another round may too.
