> Brought over on 2026-12-30 from the private lab repository where this tool is developed, unchanged below this note. Fixes to the tool are made there first and then released here. In that repository the package sits under `harness/` and its documents under `docs/harness/`, and the commit ids are that repository's.

# The second reading of the two lint answers: what was done (2026-12-30)

GPT-6.3 Astra read the answers to the first reviews of both lint fixes (the Status and Branch declarations; "Read first" and "You may change"). Its report is `lint-answers_gpt-6.3-astra-high.md`, word for word: eleven findings, five of them P1. Session a3ca93e3 (Claude Fable 5.2) wrote the answers below.

## The boundary, written before the fixes

The lesson of 2026-12-29 (`LESSONS.md`, "Six rounds on one fault ended when the trust boundary was written down") was applied here at the start:

> **Lint checks that a work order written in the plain form agrees with its header. It is not a Markdown renderer: where it cannot tell what a reader would see, it fails the order sooner than guess. It does not defend against an author who sets out to deceive it; whoever writes the order can already put any path in the header.**

So each finding is answered in one of two ways. Where an order in or near the plain form got a wrong verdict, lint is fixed. Where only a renderer could tell, lint either fails the order or the case is listed as a limit. `CONTRACTS.md` §1.3 now says this, and states the plain form.

**The stop rule, set in advance:** one round. This answer has not been read by anyone outside, and no further reading is planned before it merges; the countersign release that carries it will say so.

## The findings

| # | Finding | Reproduced here? | What was done |
|---|---|---|---|
| 1 (P1) | A visible forbidden path passes after an escaped backtick | Yes | Fixed. A line with an escaped backtick, two backticks together or an odd number of them names nothing, and in "You may change" it is an error (`prose-not-in-owns`): lint cannot say every path on it is owned. A code fence's own line is exempt |
| 2 (P1) | A `~~~` fence holding `## example` ends the section, or the part before the first section, early | Yes | Fixed. Fences of both kinds are followed: three or more backticks or tildes open one; the same character, at least as many and nothing after closes it. Before, any line starting with three backticks toggled, so a long fence holding a short one, or a closer with words after it, also went wrong |
| 3 (P1) | `"owns": null` switches off every ownership check | Yes | Fixed. An absent key is `missing-field`; a null is `bad-owns` |
| 4 (P1) | A path only in a link's destination, or in a table cell a renderer drops, satisfies both required lists | Yes | **Not fixed; a limit.** Telling it apart needs a renderer. `CONTRACTS.md` now says lint reads the text and that such a path counts. An extra path written this way in "You may change" is still refused |
| 5 (P1) | An escaped colon after a bold label (`**Status**\: open`) leaves it unchecked | Yes | Fixed. The colon may be escaped, inside the bold or after it |
| 6 (P2) | A valid "Read first" bullet with an escaped backtick elsewhere on the line loses its path | Follows from 1 | **Kept, with a message.** The line names nothing; the error now says the path stands on a line whose code spans lint cannot read. The cure is to put the path on a line of its own |
| 7 (P2) | A comment on the same line, or a diagram's `-->`, hides a visible requirement | By design | **Kept, with a message.** The error now says the path stands only on a line an HTML comment marker hides |
| 8 (P2) | Fields on one line separated by `\|` fail though they agree | By design | **Kept.** The contract now says fields that share a line are separated by ` · ` and nothing else |
| 9 (P2) | A backtick left over can match a header branch that itself holds a backtick | Yes | Fixed. A value with a backtick left over never matches, whatever the header says |
| 10 (P2) | The contract misdescribes what lint reads | Yes | Fixed in `CONTRACTS.md` §1.3: the false "not read" list is gone, the label's reach (quoted lines, tables, headings) is stated, `read_first` is said to be a list |
| 11 (P3) | Five breakages survive all 155 lint controls | Taken as given | A control for each; each of the five breakages now turns its control red |

## Checks

| Check | Result |
|---|---|
| Lint controls | 176, up from 155: 21 added, 8 with a changed expected message |
| Full selftest | PASS, 1,072 controls |
| The lint this answers (`fc03db1`) against the new and changed controls | 23 go wrong, as they should: 8 pass an order that must fail, 4 fail an order that must pass, 11 fail for another reason than the one now expected |
| One breakage at a time in the changed code (21 trials, the reviewer's five among them) | Each turns at least one control red |
| Old and new lint over real work orders: 658 orders in 24 checkouts of 5 projects | Identical output in every checkout |

One breakage trial found a line of the fix that did nothing (a second test of the fence state that could never differ from the first); it was removed.

## What no check covers

- Finding 4, as above.
- An HTML block: a renderer does not read `## ` inside one as a heading; lint does. An order written so fails, or passes, for reasons a reader cannot see. Deceit, or very unusual writing; inside the boundary's "does not defend".
- A fence indented four spaces or more is a code block to a renderer for another reason; lint treats it as a fence. Unchanged from before.
- The messages added for findings 6 and 7 look for the path in backticks on a line lint did not count. A path hidden some other way gets the plain message.
