# The review of the content gate's older gaps: what held, and what was changed (2026-12-23)

The review is `2026-12-23-content-gate-gaps_gpt-6.3-astra.md`, word for word. It read the branch at commit `51543bc` and blocked it: one P1, three P2, one P3. The reviewed files were the same before and after, by checksum.

The reviewer's scripts were read, then run on a second copy (macOS, Python 3.13.7). **Every finding reproduced.** All five were then fixed on this branch, and the examples for the first three were run again on the fixed code.

| Finding | What was changed | Control |
|---|---|---|
| P1: an `exclude` on disk and not staged hides a staged private term | In a git checkout, a pattern that is in effect on disk and not in the staged configuration is an ERROR, `[exclude-not-staged]`. An untracked configuration counts as not staged. | `error-exclude-not-staged`, `error-exclude-in-untracked-config`, `positive-exclude-staged` |
| P2: two files whose names read alike once covered are reported as one | Findings are told apart by the path as it is. The printed line still covers it, so two lines can read the same; both are counted. | `negative-two-paths-shown-alike` |
| P2: a case-sensitive term is printed when a path holds it in the other case | What is covered in print no longer depends on case. What is a finding still does. | `negative-other-case-in-a-shown-path` |
| P2: two encoding rules had no control | A tag in ISO-8859-1, and a commit that names ISO-8859-1 and holds the term as UTF-8. | `negative-history-tag-in-named-encoding`, `negative-history-utf-8-under-another-name` |
| P3: the opening text says too much about encodings, and leaves out a limit | It names KOI8-R, -T and -U, says only SHA-1 repositories have their history read, and says ref names are read whatever the range. | none: text only |

Six mutations were added to `proofs/content-gate-gaps-mutations.py`, one for each rule above that a control can break.

## Not done

- The reviewer suggested numbering two places that read alike. They are counted, not numbered.
- `staged_exclude` also reads the harness's own configuration as staged when the harness lies inside the repository being checked. No control covers that case: the shipped configuration excludes nothing.
- An outside reviewer read these fixes later the same day and blocked them: `2026-12-23-content-gate-gaps-second_verification.md`. `staged_exclude` was removed as a result.
