> Brought over on 2026-12-30 from the private lab repository where this tool is developed, unchanged below this note. Fixes to the tool are made there first and then released here. In that repository the package sits under `harness/` and its documents under `docs/harness/`, and the commit ids are that repository's.

# Review: `harness/lint-two-status-lines`

Reviewer: Gemini 4 Carbon (High), 2026-12-29. Branch: `harness/lint-two-status-lines` (`38330ab`, code commit `cf5028f`).

## Findings

1. **P2 (Reproduced) — `prose_fields()` scans inside the fenced `harness-spec` JSON header, fenced preamble blocks, inline backticks, and other fields on the same metadata line, rejecting valid single-Status-line, single-Branch-line orders that `origin/main` accepted.**
   - **Where:** `harness/harnesslib/lint.py:171-181`, `harness/harnesslib/lint.py:232-238`, `harness/harnesslib/lint.py:559-564`.
   - **What is wrong:** Two behaviors combine to break "Change nothing else about what lint accepts or refuses":
     1. `parse_prose()` (`lint.py:175-181`) toggles `in_fence` only to keep fenced `## ` lines from starting sections; it still appends every line of the fenced ` ```harness-spec ... ``` ` JSON block (and any other fenced code block before the first `## `) to `spec.preamble`. `origin/main`'s `prose_field()` stopped at the first match above the fence and never reached the JSON block or later preamble prose; `prose_fields()` scans every line of `spec.preamble`.
     2. `line.split(f"**{label}:**")[1:]` (`lint.py:235`) splits at every literal occurrence of `**Status:**` or `**Branch:**` anywhere on a line — even inside another ` · `-separated field, inside a branch name, inside a JSON string, or inside inline code backticks (`` `**Status:**` ``). (Algebraically, when the marker substring occurs at most once per line across all of `spec.preamble`, `re.search` and `split` + `re.match` are identical; they diverge on a single-Status, single-Branch order whenever that literal substring appears again on the same line or later in `spec.preamble`.)
   - **How I know:** Copied `harness/fixtures/lint/positive/project/` into temporary folders and ran `harness lint --root <copy>` with `origin/main:harness/harnesslib/lint.py` (old) and `HEAD` (new) on `001-alpha.md`:
     - *Single Status line + single Branch line where another field on the Status line mentions the marker* (Part 3 — old PASS, new FAIL):
       ```markdown
       **Status:** open · **Assignee:** Alex (**Status:** owner)
       **Branch:** `task/001-alpha`
       ```
       Old: `PASS lint: 2 spec(s), 0 lane file(s), 0 warning(s)` (exit 0).
       New: `error docs/tasks/001-alpha.md: the Status line says 'owner)', the header says 'open' (D16) [status-mismatch]` (`FAIL`, exit 1).
     - *Single Status line + single Branch line where the branch name contains `**Branch:**`* (`"branch": "task/**Branch:**-fix"`, prose `**Status:** open` and ``**Branch:** `task/**Branch:**-fix` ``):
       Old: `PASS lint: 2 spec(s), 0 lane file(s), 0 warning(s)` (exit 0).
       New: `FAIL` with 3 `branch-mismatch` errors — `'task/'` and `'-fix'` from splitting the prose value, plus `'-fix",'` from splitting `"branch": "task/**Branch:**-fix",` inside the fenced JSON header.
     - *Marker inside a valid fenced `harness-spec` JSON field* (`"assignee": {"person": "Alex (**Status:** lead)", ...}` or `"gate": {"argv": ["<root>/checks/gate.sh", "**Status:**"], "timeout_s": 120}`, with one clean `**Status:** open · **Branch:** `task/001-alpha`` line):
       Old: `PASS` (exit 0).
       New: `FAIL` with `status-mismatch` (`the Status line says 'lead)",'` and `the Status line says '"'`, respectively). Same for a fenced ```` ```markdown \n **Status:** closed \n ``` ```` block before `## Goal` (old `PASS`, new `FAIL` with `says 'closed'`).
     - *Inline backtick mention in a preamble quotation/note* (``> Keep `**Status:**` aligned with the JSON header.`` before `## Goal`):
       Old: `PASS` (exit 0).
       New: `FAIL` (`the Status line says 'aligned with the JSON header.', the header says 'open' (D16) [status-mismatch]`).

2. **P2 (Reproduced) — Splitting on `marker` before regex matching turns the next same-label marker into `$`, accepting unseparated repeat markers (and dropping an empty leading marker) that `origin/main` rejected.**
   - **Where:** `harness/harnesslib/lint.py:235-238`.
   - **What is wrong:** In `origin/main`, `$` in `(?:\s+·\s+|$)` matched only end-of-line, so a declaration before another item on the same line had to end at `\s+·\s+`. Because `prose_fields()` splits on `marker` first, `$` in `re.match(..., field)` matches immediately before the next *same-label* marker even with no ` · ` separator (whereas two *different* unseparated fields, e.g. `**Status:** open **Branch:** `task/001-alpha``, still fail). When two markers touch (`**Status:****Status:** open`), the first split chunk is `""`, `re.match` returns `None`, and the empty first declaration is silently dropped. Conversely, if `·` lacks one space (`**Status:** open ·**Status:** open`), chunk 1 is `" open ·"`, failing `status-mismatch` (`says 'open ·'`) even though both values say `open`.
   - **How I know:** Ran old and new `harness lint` on `001-alpha.md` (`"status": "open"`, `"branch": "task/001-alpha"`), each with one Status line and one Branch line (Part 3 — old FAIL, new PASS):
     - `**Status:** open **Status:** open` and ``**Branch:** `task/001-alpha` ``:
       Old: `error docs/tasks/001-alpha.md: the Status line says 'open **Status:** open', the header says 'open' (D16) [status-mismatch]` (`FAIL`, exit 1).
       New: `PASS lint: 2 spec(s), 0 lane file(s), 0 warning(s)` (exit 0).
     - `**Status:****Status:** open` and ``**Branch:** `task/001-alpha` ``:
       Old: `error docs/tasks/001-alpha.md: the Status line says '**Status:** open', the header says 'open' (D16) [status-mismatch]` (`FAIL`, exit 1).
       New: `PASS lint: 2 spec(s), 0 lane file(s), 0 warning(s)` (exit 0).

3. **P2 (Reproduced) — Backtick-blind ` · ` matching plus asymmetric `.strip("`")` lets ``**Status:** `merged · open` `` pass on a finished order and rejects a valid matching `branch` containing ` · `.**
   - **Where:** `harness/harnesslib/lint.py:236-238`.
   - **What is wrong:** `re.match(r"\s*(.+?)(?:\s+·\s+|$)", field)` stops at `\s+·\s+` even inside backticks, and `str.strip("`")` strips backticks from each end independently without requiring a balanced pair (so malformed ``**Status:** `open`` and ``**Branch:** task/001-alpha` `` also pass with 0 errors).
   - **How I know:**
     - *Should fail, passes:* Copied `positive-read-first-gone-finished/project/` (`001-alpha.md` has `"status": "merged"` and missing `read_first` entry `src/prototype.ts`) and changed line 2 to:
       ```markdown
       **Status:** `merged · open` · **Assignee:** Alex (claude-code) · **Branch:** `task/001-alpha`
       ```
       `re.match` cuts inside the backtick span at ` · ` (`"` + `merged`), `.strip("`")` removes the unmatched opening backtick to yield `"merged"`, and `open` is ignored because it lacks a second `**Status:**` marker. `harness lint` printed `PASS lint: 3 spec(s), 0 lane file(s), 0 warning(s)` (exit 0). Likewise, ``**Branch:** `task/001-alpha · task/002-other` `` against `"branch": "task/001-alpha"` exited 0 (`PASS`).
     - *Should pass, fails:* Set `"branch": "task/001 · alpha"` in the header (valid per `lint.py:322` / `CONTRACTS.md:44`) and ``**Branch:** `task/001 · alpha` `` in prose. `harness lint` exited 1 (`FAIL`): `error docs/tasks/001-alpha.md: the Branch line says 'task/001', the header says 'task/001 · alpha' (D16) [branch-mismatch]`.

4. **P2 (Reproduced) — An empty `**Status:**` or `**Branch:**` at end-of-line is silently ignored, unless followed by a trailing space.**
   - **Where:** `harness/harnesslib/lint.py:236-238`.
   - **What is wrong:** Because `(.+?)` runs before `.strip()`, `field == ""` (`**Status:**` with no trailing space) fails `re.match` and yields nothing, whereas `field == " "` (`**Status:** ` with one trailing space) lets `\s*` backtrack to `""` so `(.+?)` matches `" "` and `.strip()` yields `""`. Before ` · ` (`**Status:** · **Branch:** `task/001-alpha``), `\s+·\s+` cannot match the first dot and `(.+?)` swallows the next field.
   - **How I know:**
     - `**Status:**` (no trailing space) + ``**Branch:** `task/001-alpha` `` on `"status": "open"`: `PASS lint: 2 spec(s), 0 lane file(s), 0 warning(s)` (exit 0). Adding a second line `**Status:**` under `**Status:** merged` in `positive-read-first-gone-finished` also exited 0 (`PASS`).
     - `**Status:** ` (one trailing space) + ``**Branch:** `task/001-alpha` `` on `"status": "open"`: `error docs/tasks/001-alpha.md: the Status line says '', the header says 'open' (D16) [status-mismatch]` (`FAIL`, exit 1).
     - `**Status:** · **Branch:** `task/001-alpha`` on `"status": "open"`: `error docs/tasks/001-alpha.md: the Status line says '· **Branch:** `task/001-alpha', the header says 'open' (D16) [status-mismatch]` (`FAIL`, exit 1).

5. **P2 (Reproduced) — `docs/harness/CONTRACTS.md:70` contradicts `lint.py` when the optional header `branch` is omitted (and on what counts as a declaration).**
   - **Where:** `docs/harness/CONTRACTS.md:44`, `docs/harness/CONTRACTS.md:70`, `harness/harnesslib/lint.py:322-323`, `harness/harnesslib/lint.py:559-564`.
   - **What is wrong:** `CONTRACTS.md:70` states: *"every `**Status:**` or `**Branch:**` declaration before the first section matches the header."* In §1.1 (`CONTRACTS.md:44`, `lint.py:72,322`), `branch` is optional in the JSON header. When `"branch"` is omitted from the header, `lint.py:560-561` (`if not isinstance(h.get(key), str): continue`) skips `prose_fields()` completely, so prose `**Branch:**` declarations — even conflicting ones — are allowed without matching the header. In addition, `CONTRACTS.md:70` says "declaration before the first section", while the code matches raw substrings inside the fenced header block and inline prose (Finding 1), ignores empty end-of-line markers (Finding 4), and leaves case-insensitive comparison and backtick stripping unstated.
   - **How I know:** Removed `"branch"` from `001-alpha.md`'s JSON header and put two conflicting prose declarations before `## Goal`:
     ```markdown
     **Status:** open · **Branch:** `task/001-alpha`
     **Branch:** `task/999-wrong`
     ```
     `harness lint` exited 0: `PASS lint: 2 spec(s), 0 lane file(s), 0 warning(s)`.

6. **P3 (Reproduced) — Two rule mutations survive all 127 `lint` controls: scanning past the first `## ` heading, and skipping the first declaration when multiple declarations exist.**
   - **Where:** `harness/fixtures/lint/negative-second-status-finished/`, `negative-second-status-same-line/`, `negative-second-branch/`, `negative-multiple-prose-mismatches/`, `positive-repeated-status/`, `harness/harnesslib/lint.py:562`.
   - **What is wrong:**
     1. No control in `harness/fixtures/lint/` places a contradicting `**Status:**` or `**Branch:**` line after the first `## ` heading to lock in the "before the first section" boundary (unlike `positive-pointer-phrase-in-result`, which kills `pointer-everywhere` in `docs/evidence/b3-mutation-proof.py:62`).
     2. Every multi-declaration negative control puts a header-matching declaration first and disagreeing ones second/third; no control tests `[disagreeing first, matching second]` (override/last-wins semantics).
   - **How I know:** Copied `harness/` (`bin`, `harnesslib`, `policy`, `fixtures/lint`) into temporary directories, applied each mutation to `lint.py:562`, and ran `harness selftest lint`:
     - `prose_fields(spec.text.splitlines(), label)` (scans entire file): `PASS selftest: 127 control(s)` (exit 0).
     - `vals = list(prose_fields(spec.preamble, label)); for prose in (vals[1:] if len(vals) > 1 else vals):` (skips first when multiple exist): `PASS selftest: 127 control(s)` (exit 0).

7. **P3 (Reproduced) — Visually identical Markdown label spellings (`**Status**: open`, `**status:** open`, `__Status:__ open`) are unseen.**
   - **Where:** `harness/harnesslib/lint.py:233`.
   - **What is wrong:** `marker = f"**{label}:**"` matches only exact-case `**Status:**` / `**Branch:**` with the colon inside `**`. That obeys the writer brief's literal token (`**Status:**` / `**Branch:**` and "Change nothing else"), so it is not a regression, but a finished order can still display a conflicting rendered status line without triggering `status-mismatch`.
   - **How I know:** Added `**Status**: open` (and separately `**status:** open`) below `**Status:** merged` in `positive-read-first-gone-finished/project/docs/tasks/001-alpha.md` (with `src/prototype.ts` missing); both exited 0: `PASS lint: 3 spec(s), 0 lane file(s), 0 warning(s)`.

## Checked and found correct

- **Core multi-declaration rule (`lint.py:232-238, 559-564`):** Multiple `**Status:**` and `**Branch:**` declarations across separate lines (including Markdown list items `- **Status:** closed` and blockquotes `> **Status:** closed`) and ` · `-separated declarations on the same line are all checked; matching repeats (with uppercase and/or paired backticks) pass; each disagreeing declaration emits one `status-mismatch` or `branch-mismatch` finding naming the offending value with the existing message format and check IDs.
- **Spacing after the marker and `## ` section cutoff (`lint.py:177-181, 236`):** No space (`**Status:**closed`) and extra spaces/tabs after `**Status:**` are parsed as expected, and `**Status:** closed` placed after `## Goal` is excluded from `spec.preamble` and ignored (`PASS`).
- **All five new controls and the original-`lint.py` check (`harness/fixtures/lint/`):** Ran `python3 harness/bin/harness selftest lint` (`PASS selftest: 127 control(s)`). Audited each new fixture's `expect.json` and sibling specs (`002-bravo.md`, `003-charlie.md`): every sibling spec is clean, each negative control pins exact `errors` and `warnings` counts (`1`/`0`, or `3`/`0` with all three messages pinned in `negative-multiple-prose-mismatches`), and running `selftest lint` in a temp copy with `origin/main:harness/harnesslib/lint.py` failed all four new negative controls (`expected FAIL, got PASS`) while `positive-repeated-status` passed.
