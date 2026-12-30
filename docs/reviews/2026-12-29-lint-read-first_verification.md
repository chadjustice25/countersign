> Brought over on 2026-12-30 from the private lab repository where this tool is developed, unchanged below this note. Fixes to the tool are made there first and then released here. In that repository the package sits under `harness/` and its documents under `docs/harness/`, and the commit ids are that repository's.

# The review of the read-first fixes: what held, and what was changed (2026-12-29)

The review is `lint-read-first-checks_gpt-6.3-astra-high.md`, word for word: GPT-6.3 Astra at high effort, through `codex exec`, of Gemini's change `6bf246b`. Every finding was checked against the code before anything was changed. **All five hold.** Findings 1 and 2 were new false passes that the change had brought in. The answer was written by the coordinating session, not by Gemini.

## Where the fault lay

The brief told the writer that text inside an HTML comment "does not count", in both sections and in both directions. To do that the writer built a reader of Markdown, and a reader that skips text can be made to skip text a person sees. The fault was in the brief.

## The sentence lint has to keep true

**Every path the header names can be seen in its section, and every path that can be seen in "You may change" is owned.** Lint cannot tell for certain what a renderer shows, so each half fails closed in its own direction:

- **A path counts as named** only in a code span on a line that no HTML comment touches. A comment runs from `<!--` to the next `-->` or to the end of the section, whatever stands around the markers, and a `-->` with no comment open hides everything before it.
- **Every code span in "You may change" must be owned**, one inside a comment too. This is what lint did before the change.

A code span is read as before the change: one line, single backticks. The spaces just inside it are dropped, as the brief asked.

## What was done about each finding

| # | Finding | What was done |
|---|---|---|
| 1 | P1. A comment opener inside a fenced block, an escaped one, `<!-->` and `<!--->` hide a visible path that the header forbids | Gone with the scanner. No comment hides a span from the check that it is owned. Controls `negative-prose-after-fenced-comment-marker` and `negative-prose-in-comment-not-in-owns` |
| 2 | P1. An escaped backtick hides a real code span; in "Read first" it makes a commented path count | The spans are found as before the change, so the escaped backtick hides nothing; a line a comment touches names no path. Controls `negative-prose-after-escaped-backtick` and `negative-read-first-comment-behind-escaped-backtick` |
| 3 | P2, older than the change. A comment can make a section boundary, or swallow a section that began inside it | **Half answered.** A `-->` with no comment open in the section now hides everything before it (`negative-owns-comment-opened-before-section`). A heading inside a comment still starts a section; the contract lists it under what is not read |
| 4 | P2. Four breakages pass every control | Each now turns a control red: `positive-owns-after-comment`, `negative-read-first-not-a-string`, `negative-read-first-tab-finished`, `negative-read-first-first-not-in-prose`. Also added for the gaps it names: `negative-read-first-empty-among-good`, `positive-read-first-absolute`, and one-sided padding in `positive-owns-padded-span` |
| 5 | P2, older than the change. The contract speaks of code spans in general; lint reads those on one line, and counts a path in a link definition | The contract now says what lint reads and lists what it does not: a span over several lines, a path in a link definition or an HTML attribute |

From the reviewer's table of other differences:

- **U+0080 to U+009F and U+2028 in a `read_first` entry:** refused now. An entry must be made of printable characters, so no control, format or line-separator character, and no space but the plain one. Control `negative-read-first-line-separator`.
- **Double backticks paired by their length:** withdrawn with the scanner. Lint reads them as it did before the change.
- **One bad entry no longer stops the checks of the others:** kept, as the reviewer judged.

## Checks after the changes

| Check | Result |
|---|---|
| The lint group with Gemini's `lint.py` and the controls as they are now | the nine controls for the findings above go wrong, as do the three whose message changed |
| Nine breakages of the new code, each in a copy (the reviewer's four, and five of the session's) | each is caught, seven by one or two controls written for it |
| Lint before Gemini's change and lint now, over the real work orders of 20 checkouts of five projects | the same output, byte for byte |
| Full selftest | 1051 of 1051 pass |

**No outside reviewer has read this answer.**
