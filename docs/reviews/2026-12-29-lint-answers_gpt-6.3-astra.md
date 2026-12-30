> Brought over on 2026-12-30 from the private lab repository where this tool is developed, unchanged below this note. Fixes to the tool are made there first and then released here. In that repository the package sits under `harness/` and its documents under `docs/harness/`, and the commit ids are that repository's.

> The reviewer's final message, word for word. GPT-6.3 Astra at high effort, through `codex exec`, on 2026-12-29, 20:48 to 20:54 PST, 71,133 tokens, exit 0. It read a clone of `harness/lint-read-first-checks` at `fc03db1`, in a folder outside the repository, with `lint-answers_second-review-brief.md` as its brief. What was done about each finding is in `lint-answers_verification.md`. (A second copy of this run was started by mistake and stopped; `LESSONS.md` has the entry.)

# Second review of the lint answers

Reviewed `harness/lint-read-first-checks` at `fc03db1` against `origin/main` at `47ba16b`. The two reviewed files match `c98b6fc`. I ran lint inside fresh fixture copies with the gate placeholder expanded. Examples edit `positive/project/docs/tasks/001-alpha.md` unless noted. Passes had zero warnings. I checked rendering with Marked 15.0.12.

## Findings

1. **P1 · Reproduced · A visible forbidden path passes after an escaped backtick.** `harness/harnesslib/lint.py:76,222–224,603–605`. Append this bullet to “You may change”.

   ```markdown
   - \`src/alpha.ts `package.json`
   ```

   Marked printed a literal backtick followed by src/alpha.ts and `<code>package.json</code>`. The header explicitly forbids it. The regex consumes the first two backticks, trims the intervening text to the owned `src/alpha.ts` and misses the real span. HEAD passed both specs. Main failed with `prose-not-in-owns` on the trailing space in `src/alpha.ts `. Reject ambiguous delimiters or check every possible visible span before accepting ownership.

2. **P1 · Reproduced · A fenced example ends both checks early.** `harness/harnesslib/lint.py:171–181,597–605,612–617`. Append this to “You may change” after the owned paths.

   ```markdown
   ~~~text
   ## example
   ~~~

   - `package.json`
   ```

   Marked put the heading in a code block and the forbidden bullet under “You may change”. In a separate copy of `positive-read-first-gone-finished`, insert the same block before the JSON fence with `**Status:** open` in place of the bullet. Marked showed the contradiction before the first section. Lint retained the merged exemption for missing `src/prototype.ts`. Both versions passed both orders. Only triple backticks toggle the fence flag, so lint starts a fictitious section at `## example`. Reject uncertain section boundaries before slicing the preamble or body.

3. **P1 · Reproduced · Null ownership disables all prose ownership checks.** `harness/harnesslib/lint.py:348–350,369,413–419,598`. Replace the whole ownership list with `"owns": null` and add a normal `package.json` code bullet under “You may change”. Both versions passed. Presence satisfies the required-key test, the null case returns an empty list without reporting an error, and the list guard skips D16. Distinguish an absent key from explicit null.

4. **P1 · Reproduced · Invisible link destinations satisfy both required lists.** `harness/harnesslib/lint.py:222–224,599–611`. Replace the sole bullets naming the respective files in “Read first” and “You may change” with these lines, one per section.

   ```markdown
   - [Guide](<#` src/types.ts `>)
   - [Adapter](<#` src/alpha.ts `>)
   ```

   Marked displayed only Guide and Adapter. The paths appeared solely in encoded destinations. The exclusion mentions reference definitions. These are inline links. HEAD passed after trimming. Main reported `read-first-not-in-prose`, `owns-not-in-prose` and `prose-not-in-owns`. Single-column tables with an extra path cell gave the same results. This “Read first” row displayed only Guide.

   ```markdown
   | Reference |
   | --- |
   | Guide | ` src/types.ts ` |
   ```

   Require an unambiguous visible occurrence for each path.

5. **P1 · Reproduced · An escaped colon leaves both bold labels unchecked.** `harness/harnesslib/lint.py:276–280,615–617`. In `positive-read-first-gone-finished`, insert the following before the JSON fence.

   ```markdown
   **Status**\: open
   __Branch__\: task/999-other
   ```

   Marked produced `<strong>Status</strong>: open` and `<strong>Branch</strong>: task/999-other`. Both versions passed all three specs against `merged` and `task/001-alpha`. The regex requires a literal colon immediately after optional whitespace. Recognize or reject the escaped separator.

6. **P2 · Reproduced · A valid “Read first” bullet loses its path.** `harness/harnesslib/lint.py:76,224,608–611`. Replace the types bullet with this line.

   ```markdown
   - For the literal \` token, read `src/types.ts`.
   ```

   Marked rendered the path as code. Main passed. HEAD paired the escaped tick with the opening delimiter and reported `read-first-not-in-prose`. This is the other consequence of finding 1 for orders about Markdown.

7. **P2 · Reproduced · Routine annotations and diagrams can erase visible requirements.** `harness/harnesslib/lint.py:246–255,599–611`. Adding `<!-- adapter only -->` after the alpha bullet on the same line and `<!-- start with the shared types -->` after the types bullet changed a main pass to `owns-not-in-prose` and `read-first-not-in-prose`. Separately, appending a fenced Mermaid diagram containing `graph LR` then `Parser --> Adapter` to “Read first” changed a pass to two `read-first-not-in-prose` errors. Marked showed both paths. These follow the deliberate comment policy. Inline editing notes are especially plausible. Tell authors which marker suppressed the line or section.

8. **P2 · Reproduced · A pipe-separated metadata line fails with matching fields.** `harness/harnesslib/lint.py:277–283,615–617`. Substitute this for line 2.

   ```markdown
   **Status**: open | **Assignee**: Alex (claude-code) | **Branch**: `task/001-alpha`
   ```

   Main passed. HEAD reported `status-mismatch` because it took the rest of the line as the status. The widened label syntax now reaches this ordinary layout. The documented separator policy explains the failure. One field per line avoids it.

9. **P2 · Reproduced · A leftover backtick can match the branch.** `harness/harnesslib/lint.py:280–283,367–368,615–617` and `docs/harness/CONTRACTS.md:44,70`. Use this JSON field and prose declaration.

   ```text
   "branch": "`task/001-alpha",
   **Branch:** `task/001-alpha · task/999-other`
   ```

   Marked showed one code span containing both names. Main reported `branch-mismatch`. HEAD passed because cutting at the middle dot leaves exactly the header string, including the opening backtick. The contract promises rejection. Reject residual backticks explicitly before comparing.

10. **P2 · Reproduced · D16’s exclusions misdescribe what lint reads.** `docs/harness/CONTRACTS.md:70` and `harness/harnesslib/lint.py:76,174–181,224,277–280,599–617`. Both ``[old]: /path "`src/types.ts`"`` and ``<span data-hint="`src/types.ts`">Types</span>`` passed separately in place of the required types bullet. Their `package.json` equivalents under “You may change” each raised `prose-not-in-owns`. A table row `| **Status:** | closed |`, a heading `### **Status:** closed` and even mixed delimiters `**Status:__ closed` each raised `status-mismatch` before Goal. Lint scans raw text in these contexts. Describe the actual matching rules and the gaps in findings 1, 2, 4, 5 and 9. The `read_first` row at line 47 matches validation and the finished-order exemption. Specify that the field takes a list.

11. **P3 · Reproduced · Five independent breakages survive every lint control.** `harness/fixtures/lint/` and `harness/harnesslib/lint.py` below. In five separate copies of the whole harness, `python3 harness/bin/harness selftest lint` exited 0 with **155/155** each time. Each extra order failed on HEAD with the indicated error and passed on its corresponding mutant.

   | Function and line | Single change | Extra order and HEAD error |
   |---|---|---|
   | `prose_fields:278` | Skip lines starting with `>` | Add `> **Status:** closed` before Goal → `status-mismatch` |
   | `code_spans:224` | Slice each line’s matches to `[:1]` | Add `` - `src/alpha.ts` and `package.json` `` under “You may change” → `prose-not-in-owns` |
   | `shown_lines:245` | Replace `continue` after a close with `break` | Insert `<!-- old --> <!--` above the types bullet and leave the second comment open → `read-first-not-in-prose` |
   | `good_read_first:259` | Also require `entry.isascii()` | In the merged fixture replace the prototype header entry with `src/café.ts` and remove its bullet → `read-first-not-in-prose` |
   | `check_read_first:444` | Exempt `in progress` from existence checks | Change the header and prose status in the prototype order to `in progress` → `missing-read-first` |

## Status and Branch review

1. **Not closed, by design.** A quoted marker in the JSON assignee still triggers `status-mismatch`. A literal example in a template note is plausible.
2. **Closed.** Agreeing adjacent declarations pass and an empty first declaration fails.
3. **Partly closed.** The merged/open example fails. A branch containing a spaced middle dot still fails even when correct, and finding 9 passes.
4. **Closed.** An empty final declaration triggers a mismatch.
5. **Partly closed.** The optional branch and case rules are accurate. Findings 9–10 contradict the remaining wording.
6. **Closed.** Controls now exercise a disagreeing first declaration and a declaration after the first section.
7. **Partly closed.** All three reported spellings work. Finding 5 renders the same labels and passes.

## Read first and You may change review

1. **Closed.** Literal comment markers no longer exempt the original forbidden spans from the ownership check.
2. **Partly closed.** Both original examples now fail. Findings 1 and 6 show escaped ticks still change which spans count.
3. **Partly closed.** A stray closer hides earlier lines, but a commented heading still cuts off ownership checks. Finding 2 needs no comment.
4. **Closed.** The four original mutations have targeted controls. Finding 11 covers different gaps.
5. **Partly closed.** The one-line limit is explicit. The invisible reference definition still counts despite the exclusion in D16.

## Checked and found correct

- Matching repeats and paired backticks passed. A second conflicting branch failed. Omitting the header branch skipped comparison.
- Omitted and absolute `read_first` passed. A mixed list reported null, U+0085, U+200D and U+00A0 individually and still reported a separate missing file and its absent prose entry.
- I ran only the lint group for the mutations. The clone stayed clean.

**Status and Branch — Fix 2, 5, 9 and the declaration wording in 10 before merging.**

**Read first and You may change — Fix 1–4, 6 and the path wording in 10 before merging.**