# What was done about the second public-terms review (2026-12-18)

The review is `2026-12-18-public-terms-round-2_gpt-6.3-astra.md`, word for word; its probe scripts are in `2026-12-18-public-terms-round-2_probes/`, unchanged. The reviewer was GPT-6.3 Astra through Codex at high effort (146,619 tokens, 815 seconds), reading the branch at commit `534eb01` in a copy without history.

It blocked the reworked change (a term's `public_in` in the content gate). All seven examples from the first review were closed, but four of the rules still gave way to a variant, and four older defects of the gate itself were found on the way. Each of the sixteen findings was run again here with the reviewer's own scripts before anything was changed: fifteen hold in full, one in part, none was rejected.

| # | Finding | Holds? | What was done | Controls (in `fixtures/content/` unless said) |
|---|---|---|---|---|
| 1 | A range hid a private file under a public folder, and missed a path made of a folder kept from before the range | Yes. git lists only the folders a range adds; a folder kept as it was is not among them, and it was read as empty | Each commit's folders are read whole, whatever the range lists. A folder that is not here is an ERROR | `negative-public-range-folder-kept-from-before`, `negative-history-range-path-kept-from-before` |
| 2 | "Every path it was ever kept under" was asked only of the range | Yes | For a public term, the paths come from every commit of every branch and tag, whatever `--range` says, and from what is staged. With `--history`, a file as it is now is judged the same way: by every path its stored form was kept under, not only the path it has now | `negative-public-range-copy-on-another-branch`, `negative-public-range-renamed-before-it`, `negative-public-staged-copy-elsewhere`, `positive-public-range` |
| 3 | An incomplete checkout could get exceptions | In part. (a) `GIT_SHALLOW_FILE` in the environment hid a shallow clone: yes, fixed, git no longer inherits it. (b) A partial clone: the reviewer's case gave the right answer (the clone lacked one old file's content, which nothing asked for; paths come from folders, and those were there). What changed is that every folder of every branch is now read for a public term, and one that is absent is an ERROR. A partial clone is not looked for as such. (c) A sparse checkout: left as it is. A file left out of it is read as staged and judged by its path, which the person named; the description asks for the top of a checkout that is not shallow, not for every file on disk. A control now states it | `error-history-shallow-edge-named-elsewhere`, `negative-public-shallow-edge-named-elsewhere`, `positive-public-sparse-checkout`. No control for a partial clone: a control cannot make a clone |
| 4 | A folder whose mode is written `040000` was taken for a file, and its private copy lost | Yes | The mode is read as a number, as git reads it | `negative-public-folder-mode-written-long` |
| 5 | Malformed lines still passed as identities | Yes | An identity is a line in its own place (author and committer straight after the tree and parents; tagger as a tag's fourth line) with a name, a space, an address in `<>`, a time and a zone, and no control character. If the author's line is not in form, the committer's is not taken either | `negative-public-author-no-space-before-address`, `negative-public-author-with-control-character`, `negative-public-committer-after-author-not-in-form`, `negative-public-tagger-after-bare-tagger`, `negative-public-tagger-no-space-before-address` |
| 6 | A term that ends in `/` was printed all but whole in a folder's path (older than this change) | Yes | Covering a term reaches one `/` past the end of the text, so a path printed without its last `/` is covered too, in every message | `negative-history-path-term-ends-in-slash`, `error-path-given-term-ends-in-slash` |
| 7 | A number too large to be finite, in the personal layer, was printed back as written (older) | Yes | The settings loader no longer repeats the number. Work orders and records still do: they are not private files | `error-personal-layer-number-too-large` |
| 8 | A `parent` line after the committer was not read (older) | Yes | Only the parent lines straight after the tree are skipped; any other is read like any header | `negative-history-parent-line-out-of-place` |
| 9 | A commit that names another encoding for its text could hide a term with a letter outside ASCII (older; it was a stated limit) | Yes | A commit or tag that names an encoding is read as its bytes and as that text. An encoding that cannot be read is an ERROR | `negative-history-message-in-named-encoding`, `error-history-encoding-not-readable` |
| 10 | The selftest's own leak check let three kinds of leak through | Yes, all three | The JSON output's strings are checked once parsed as well as its text; a key's name is exempt only where it is a key; a `public_in`'s places are exempt only in a term the command itself would take | `fixtures/module/positive-content-leak-check` |
| 11 | Filling in `<first-commit>` rewrote the layer (two `term` keys became one) and could write through a link | Yes | A layer that names a key twice is left as written, and so is one that is a link; the file is replaced, not written through | `error-public-in-term-key-twice`. No control for the link: it needs a link to an absolute path inside a control |
| 12 | What a path pattern was checked for was not what fnmatch matched | Yes | `[` is not taken in a pattern at all (a name that holds one is written with `?`), and a C1 control character is refused. A space at an end stays refused, on purpose: it is far more often a slip than a file's name, and `?` names such a file | `error-public-in-where-with-a-set`, `error-public-in-where-c1-control-character` |
| 13 | A second committer line, a bare repository and public terms with a range had no control | Yes | Controls added. The reviewer's surviving mutation was of code that is gone; the mutations of the new, by-place reading are in the proof | `negative-public-second-committer-line`, `negative-public-bare-repository`, the range controls of findings 1 and 2 |
| 14 | The proof could count a failed run as clean | Yes | The proof holds the selftest's own count of controls run and wrong against the lines it printed. The reviewer's script now ends in a refusal | none: the reviewer's `structural.py` is the check |
| 15 | The history check built the full set of paths once for every matching line | Yes | Once for a stored file, once for a path, and the decision once for a term and place. The reviewer's script: 25.6 MiB at 800 names and lines before, 0.4 MiB after | none |
| 16 | A tag straight on a file or folder that a commit also holds at a named path passes, and nothing said so | Yes, as a gap in the description | The description says it: a file a tag names directly has no path, so it is not public, unless a commit holds the same file at a path that is named | `positive-public-tag-names-a-file-a-commit-holds` |

## Still taken as an identity

The reviewer's script for finding 5 also tries these, and they pass as identities now as before: an empty address (`<>`), an address with spaces in it, a zone such as `+9999`, and an author line followed by a continuation line. git's own check accepts the first three. In the last, the author's line is itself in form, and the continuation is read as a header like any other.

## Older controls that changed

- `negative-public-stored-copy-elsewhere` and `negative-public-stored-renamed` used to count the file as it is now as public and report only the stored one. Both are findings now (finding 2), and the controls say so.
- `negative-history-other-header` made its extra header with git's own `encoding` setting, naming a term. That is now an ERROR (finding 9) and has its own control; this one adds a header of another name.

## Limits that remain

- A file's content is matched as bytes. A term with a letter outside ASCII is not found in a file kept in another encoding, such as UTF-16.
- The paths asked for a public term are those of branches (local and remote-tracking), tags and HEAD. What only the stash, a note or the reflog holds is not asked unless `--range` reads it.
- An encoding is read with Python's codecs, whose names are nearly but not exactly git's.

## Run after the fixes

| Check | Result |
|---|---|
| `bin/harness selftest`, macOS, Python 3.13.7 | 586 controls pass (558 before: 27 in `content`, 1 in `module`) |
| `proofs/content-public-terms-mutations.py` | 42 mutations (26 before), each turns the expected controls red, 0 wrong. Four whose code is gone were dropped and twenty added; four were re-pointed at lines that moved; five older expected sets grew by new controls that also catch them. The proof now runs several mutations at a time, each in its own copy |
| The reviewer's scripts, run again against the fixes | Every false pass in findings 1 to 9, 12 and 13 is now a finding, an ERROR or a refused setting; `cost.py` peaks at 0.4 MiB where it was 25.6; `structural.py` ends in the proof's refusal |

Two things the proof showed while it was being written:

- Two new mutations were broader than their names. "The committer is taken after an author not in form" dropped the author's line instead of reading it as a header, and "an encoding that cannot be read is passed over" stopped reading every named encoding. Both were narrowed until each turns only its own control red.
- A mutation that takes out the two questions that name a bare repository turns nothing red: `negative-public-bare-repository` is held by another check as well (a bare repository has no top folder). The control stays; the mutation was not kept.

## Not done

- No reviewer has read these fixes. A third review needs its own approval.
- Linux and Windows were not run here; CI runs Linux on the push.
