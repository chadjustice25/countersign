> Brought over on 2026-12-30 from the private lab repository where this tool is developed, unchanged below this note. Fixes to the tool are made there first and then released here. In that repository the package sits under `harness/` and its documents under `docs/harness/`, and the commit ids are that repository's.

# The review of the two-Status-lines fix: what held, and what was changed (2026-12-29)

The review is `lint-two-status-lines_gemini-4-carbon-high.md`, word for word: Gemini 4 Carbon at high effort, through agy, of Codex's change `cf5028f`. Every finding was checked against the code before anything was changed. **All seven hold as described.** The answer was written by the coordinating session, not by Codex.

## The sentence lint has to keep true

**Every place before the first section where the order shows a Status or a Branch label in bold says what the header says.** Where lint cannot be sure what a line shows, it fails: an order that is refused wrongly is rewritten in a minute, and one that is passed wrongly takes the exemption a finished order has.

## What was done about each finding

| # | Finding | What was done |
|---|---|---|
| 1 | The label is found inside the fenced header, in another field and in a code span, so orders the old code passed now fail | **Kept, on purpose, and now stated in the contract.** To skip fences and code spans lint would have to read Markdown as a renderer does, and each rule for skipping is a way to hide a declaration. Pinned by the control `negative-status-inside-another-field` |
| 2 | `**Status:** open **Status:** open` passes where the old code failed; `**Status:****Status:** open` drops the empty first declaration | The first is two declarations that both agree with the header, which is no fault, and is stated in the contract. The second now fails: an empty value is a value (see 4) |
| 3 | `` **Status:** `merged · open` `` passes on a finished order; a lone backtick is stripped | Only one whole pair of backticks around the value is dropped. A value with a backtick left over does not match. Control `negative-status-half-backticked` |
| 4 | An empty declaration at the end of a line is ignored | An empty value does not match the header. Control `negative-status-empty` |
| 5 | The contract's sentence is wrong when the header has no `branch`, and does not say what a declaration is | The sentence is rewritten: what counts as a declaration, where its value ends, that case is ignored, and that `**Branch:**` is not checked without a header `branch` |
| 6 | Two breakages pass every control: scanning past the first heading, and skipping the first of several declarations | Controls `positive-status-after-first-section` and `negative-first-status-disagrees`. Each breakage now turns its control red |
| 7 | `**Status**: open`, `**status:** open` and `__Status:__ open` are not seen | Seen now: any letter case, `**` or `__`, the colon inside the bold or after it. Control `negative-status-other-spellings`. A label in italics, in a table or as a heading is still not seen, and the contract says so |

## Checks after the changes

| Check | Result |
|---|---|
| The lint group with Codex's `lint.py` and the six new controls | three go wrong (`negative-status-empty`, `-half-backticked`, `-other-spellings`); the other three pin behaviour Codex's code already had |
| Five breakages of the new code, each in a copy (the reviewer's two, and: drop empty values, strip backticks one side at a time, exact spelling only) | each is caught by exactly the one control written for it |
| Lint with Codex's code and with the answer over the real work orders of 20 checkouts of five projects | the same output, byte for byte |
| Full selftest | 1029 of 1029 pass |

**No outside reviewer has read this answer.**
