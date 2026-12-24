<!-- The third outside review of the public-terms change, word for word. Reviewer: GPT-6.3 Astra (Codex, high effort, ChatGPT Plus plan), 2026-12-23, 16:27 to 16:39 PST. It read the branch as it stood at commit 24d0942, in a copy without history. Its two main scripts are in 2026-12-23-public-terms-round-3_probes/; its other links are to files that were not kept. What was done about it: 2026-12-23-public-terms-round-3_verification.md. -->

# Third review of `public_in`

**Block.** The original examples are substantially better handled. I found quiet passes in ordinary Git operations as well as malformed objects. One regression lets staging a file authorize an otherwise private tag-only blob.

All **168 content controls passed**, and all **42 mutations produced exactly their expected failures**. The uncovered cases are outside those controls.

I tested on macOS, Python 3.13.7, Apple Git 2.54.0. I reversed `fixes.diff` in a disposable copy to distinguish regressions from surviving defects. Nothing under `src/` was changed.

## Reproduction

Run from the review directory.

```bash
export HOME="$PWD/scratch/home" TMPDIR="$PWD/scratch/tmp" PYTHONDONTWRITEBYTECODE=1; mkdir -p "$HOME" "$TMPDIR"
```

The two [review](scratch/review.py) and [follow-up](scratch/follow.py) scripts create disposable repositories, run the real CLI and summarize its JSON. `PASS(0 found, 2 public)` means zero findings and two exempted hits. File references below are relative to `src/`.

## P1 — Merge blockers

### 1. Staging a file makes a tag-only blob public — regression, row 16

`harnesslib/content.py:842–855,864–875`

The specification requires a **commit** to hold a directly tagged blob at a named path. The new index collection supplies that evidence even when no commit has ever held the blob.

```text
$ python3 scratch/review.py tagged
committed paths: safe
tag plus index PASS(0 found, 2 public)
tag alone FAIL(1 found, 0 public)
```

The previous implementation reported the tag even with the file staged.

**Fix:** Keep committed paths separate from staged paths. Staging may disqualify an exception, but cannot establish the required committed occurrence of a directly tagged blob.

### 2. A merge conflict loses a private version — row 2

`harnesslib/content.py:489–490,943–945`

Three index stages contain the term on the same line. One stage's blob was previously stored under `private`. Deduplication discards its object ID before the new historical-path check runs. The surviving ID depends on object ordering.

```text
$ python3 scratch/review.py conflict
three stages PASS(0 found, 2 public)
stage 3 alone FAIL(1 found, 1 public)
```

The probe uses a real conflicting merge and verifies that stage 3 is identical to the historical private blob.

**Fix:** Preserve all contributing object IDs until authorization is decided. Coalesce displayed findings afterwards.

### 3. The current-file exception still depends on how the command was invoked — row 2

`harnesslib/content.py:448–452,481–482,941–953`

A private-to-public rename passes without `--history`. Selecting only the public path also bypasses an existing private staged copy. The opening rule at lines 32–35 has no such qualification.

```text
$ python3 scratch/review.py aliases
renamed PASS(0 found, 1 public) FAIL(2 found, 0 public)
selected pub PASS(0 found, 1 public) FAIL(2 found, 0 public)
```

The columns are ordinary check and history check.

Even with history enabled, an unstaged copy of the exact formerly private content gets a different answer when staged.

```text
$ python3 scratch/review.py disk
disk PASS(0 found, 1 public)
staged FAIL(1 found, 0 public)
```

**Fix:** Collect authorization evidence independently of reporting scope. Identify differing disk content by its stored blob equivalent, or withhold the exception when that identity is unknown.

### 4. A selected current path bypasses the folder rule — row 1

`harnesslib/content.py:440–446,843–848,856–861`

The historical folder check now considers descendants correctly. Current path hits still receive a singleton path set. Select `canary77/pub` with an unnamed sibling `canary77/private` and only the selected file matters.

```text
$ python3 scratch/review.py folder
staged siblings PASS(0 found, 1 public)
committed siblings PASS(0 found, 1 public)
full history FAIL(1 found, 1 public)
```

The second run selects a range preceding the folder.

**Fix:** Apply the same descendant test to current folder-name hits using the complete index and historical paths, regardless of selected files.

### 5. Git-readable trees still disappear — rows 1 and 4

`harnesslib/content.py:531,546–550,609–612,816–825`

An uppercase hexadecimal tree ID is accepted by Git. `commit_parts` silently treats it as an ordinary header, losing that commit's root. A subtree already visited at a public location then conceals its private occurrence as another branch's root.

```text
$ python3 scratch/follow.py rootcase
lower x FAIL(2 found, 0 public) FAIL(2 found, 0 public)
upper x PASS(0 found, 2 public) FAIL(2 found, 0 public)
```

The columns are default history and `--range HEAD`. Git lists `x` in both commits.

There is also a range miss with no exception configured.

```text
$ python3 scratch/review.py uppercase
lower docs/file FAIL(1 found, 0 public)
upper docs/file PASS(0 found, 0 public)
```

A separate malformed tree entry defeats the new numeric-mode handling. A file name ending in `/` is treated as a folder by downstream code despite its file mode.

```text
$ python3 scratch/review.py trees
100644 private FAIL(2 found, 0 public)
100644 private/ PASS(0 found, 2 public)
040000 private/file FAIL(2 found, 0 public)
4440000 private/file traceback OverflowError: mode out of range
```

**Fix:** Require a usable root for every commit. Normalize accepted hexadecimal IDs. Reject invalid tree components and out-of-range modes with `ContentError`. Carry the parsed directory flag through traversal.

### 6. Malformed identities still qualify — row 5

`harnesslib/content.py:529–530,551–555,566–568`

The expression rejects ASCII controls but accepts UTF-8 C1 controls and a name consisting entirely of spaces.

```text
$ python3 scratch/review.py ids
tab FAIL(1 found, 0 public)
U+0085 PASS(0 found, 1 public)
spaces PASS(0 found, 1 public)
```

Both passes contradict the stated requirement for a name and no control character.

**Fix:** Validate the decoded identity fields, require a nonblank name and reject Unicode control characters. Withhold the exception if decoding is uncertain.

### 7. A complete private term can still be printed — row 6

`harnesslib/content.py:256–265,298–311,586–587`

Masking inherits `word` matching boundaries. With `word: true` and term `acct/canary77/`, the folder itself is masked but the complete term appears in the file labels.

```text
$ python3 scratch/follow.py wordpath
['acct/canary77/file', 'history acct/canary77/file (blob e0d6390987)', 'history path <term 1> (tree 8c1851cd9a)']
["the --json output holds string 1 of the case's private ones"]
```

The second line comes from the project's own leak checker. The new encoding diagnostic has the same problem.

```text
$ python3 scratch/review.py redact
Xcanary77.md
ERROR content: commit 06cd5f3b55 names an encoding for its text that cannot be read here (xcanary77), so a term in it could be missed [encoding]
```

**Fix:** Use a separate literal matcher for redaction without word-boundary assertions. Retain overlap handling and the trailing-slash fix.

### 8. Named encodings can still hide what Git displays — row 9

`harnesslib/content.py:572–596`

Git and Python disagree on a valid Shift_JIS message. Git displays the configured term `abc¥123`. The checker passes. Invalid ASCII and UTF-8 also pass because decoding replaces errors or skips decoding. An accepted Python codec crashes the CLI.

```text
$ python3 scratch/review.py enc
git abc¥123 python abc\123
SHIFT_JIS PASS(0 found, 0 public)
idna traceback UnicodeError: Unsupported error handling: replace
ascii PASS(0 found, 0 public)
UTF-8 PASS(0 found, 0 public)
iso-8859-1 FAIL(1 found, 0 public)
```

**Fix:** Restrict supported encodings to ones whose interpretation is established, decode strictly, and turn unsupported or invalid input into ERROR. Preserve the raw scan. The Shift_JIS discrepancy is serious enough to block.

## P2 — Should be fixed

### 9. A range misses a newly private occurrence of old content — row 2

`harnesslib/content.py:749,779–782,816–841`

Rename a public file to `private`, then delete it within the range. The range contains the private occurrence, but Git omits the reused blob from its transfer list. Nothing generates a content hit.

```text
$ python3 scratch/review.py rename
R100    pub    private canary77
range PASS(0 found, 0 public) full FAIL(1 found, 0 public)
```

The wording about files a range adds partly explains this behavior. It makes a range unsafe as a check of newly published filenames and their contents.

**Fix:** Scan reused blobs at newly introduced paths, or explicitly limit the command's guarantee and discourage range checks as publication gates.

### 10. Tag-only folders receive inconsistent answers — row 16

`harnesslib/content.py:823–855`

The range's loose-folder classification happens before the other branches' trees are collected. A shared public subtree produces a false finding with `--range=--tags`.

```text
$ python3 scratch/review.py shared
default PASS(0 found, 2 public) tags FAIL(1 found, 1 public)
history path <term 1> (tree c57204d8ef, held by a tag)
```

Conversely, a private folder held only by a tag disqualifies a shared blob in full history but disappears from the evidence for `--range HEAD`.

```text
$ python3 scratch/follow.py tagonly
default FAIL(2 found, 0 public) HEAD PASS(0 found, 2 public)
```

**Fix:** Collect committed trees and direct tag targets before classifying pathless objects. Apply one consistent rule across ranges.

### 11. The replacement file writes through a symlink — regression, row 11

`harnesslib/selftest.py:1106–1109`

The original `content.json` symlink case is fixed. A copied `content.json.new` symlink now redirects the write into its external target.

```text
$ python3 scratch/review.py link
case passed True external file changed True
```

**Fix:** Create an exclusive temporary file in the destination directory, then replace the layer.

### 12. The leak checker exempts places in a rejected layer — row 10

`harnesslib/selftest.py:936–968`

A duplicate `term` key causes the CLI to reject the layer. The leak checker uses ordinary JSON loading, retains the last key and treats the resulting `public_in` as valid. Injecting its private place into both outputs escapes detection.

```text
$ python3 scratch/review.py layer
CLI ERROR private strings ['other', 'spare'] injection problems []
```

**Fix:** Refuse duplicate keys and invalid numbers before granting any place exemptions in `case_terms`.

### 13. The allocation problem moved to current files — regression, row 15

`harnesslib/content.py:943–945`

The historical blob cache works. Each matching staged line still constructs its own union of all stored paths.

```text
$ python3 scratch/review.py cost
200 2.1 MiB
400 6.6 MiB
800 25.5 MiB
```

The same 800-line, 800-alias measurement before the fixes used 0.4 MiB.

**Fix:** Cache one immutable complete path set per stored object and reuse it for every current hit.

## Disposition of the sixteen previous findings

| Row | Result |
|---|---|
| 1 | Original reused-folder cases fixed. Current folder and uppercase-root variants remain. |
| 2 | Original branch, rename and index cases fixed with history. Findings 2–4 and 9 remain. |
| 3 | Fixed under the revised checkout contract. Hidden shallow boundaries fail, and missing required folders produce ERROR. |
| 4 | `040000` fixed. Malformed tree components and mode overflow remain. |
| 5 | Original malformed lines fixed. C1 controls and blank names remain. |
| 6 | Original slash case fixed. Word-boundary redaction still leaks. |
| 7 | Fixed. Numeric overflow no longer repeats the number in the tested commands or formats. |
| 8 | Fixed. Both misplaced parent and ordinary extra headers produce findings. |
| 9 | Latin-1 fixed. Finding 8 remains. |
| 10 | Original three leak injections caught. Duplicate-key variant remains. |
| 11 | Duplicate keys and original link fixed. Replacement link remains. |
| 12 | Fixed under the deliberately narrower pattern grammar. |
| 13 | Fixed. Second committer, bare repository and range controls exist and pass. |
| 14 | Fixed. The missing-positive-control probe ends in `Unfinished`, correctly rejecting zero reported failures. |
| 15 | Historical allocation fixed. Current-file allocation regressed. |
| 16 | Shared direct blob documented and tested. Findings 1 and 10 remain. |

## Specification and controls

The opening text needs three clarifications beyond the implementation fixes.

- **File encoding.** Lines 14–17 and 46–48 should explicitly say that files are searched for UTF-8 byte sequences. Even ASCII terms disappear in UTF-16LE files.
- **History scope.** Lines 61–65 mostly describe the intended refs correctly. State that other refs and reflog-only history supply no authorization evidence unless actually traversed. Document the reused-blob range limitation.
- **Identity grammar.** Lines 24–26 should explicitly describe empty addresses, addresses containing spaces, syntactic time zones and separately scanned continuation lines. I would accept those four stated exceptions if documented.

```text
$ python3 scratch/review.py limits
UTF-16LE PASS(0 found, 0 public)
stash default PASS(0 found, 0 public) all refs FAIL(1 found, 0 public)

$ python3 scratch/follow.py ascii_ids
space PASS(0 found, 1 public)
empty PASS(0 found, 1 public)
zone PASS(0 found, 1 public)
continuation PASS(0 found, 1 public)
```

The file-encoding and ref-scope limits are acceptable if explicit. The demonstrated disagreement over decoded Git messages is not.

**P3 — Sparse checkout control lacks a precondition assertion.** `fixtures/content/positive-public-sparse-checkout/expect.json:2–5`. Removing the sparse step still passes.

```text
$ python3 scratch/review.py sparse
original True
without sparse step True
```

Assert that `README.md` is absent on disk and remains in the index. The other new controls generally exercise their stated examples. The bare control exercises `core.bare=true`, with the independent checkout-top check also protecting it.

## Verification

```text
$ python3 src/bin/harness selftest content
PASS selftest: 168 control(s), each with its verdict and exact reason; hook adapter agreed with the CLI on 0

$ (cd src && python3 -u proofs/content-public-terms-mutations.py)
PASS public-terms mutation proof: 42 mutation(s), 0 wrong
```

The module leak-check probe passed too. The ordinary branch, merge, rename, annotated-tag and remote-tracking probe passed all four scopes.

```text
$ python3 scratch/follow.py real
[] PASS(0 found, 2 public)
['--range', 'HEAD~1..HEAD'] PASS(0 found, 1 public)
['--range=--tags'] PASS(0 found, 2 public)
['--range=--remotes'] PASS(0 found, 2 public)
```

The baseline comparison is reproducible with `python3 scratch/compare.py tagged link cost`. Its corresponding results were `FAIL(1 found, 1 public)`, `external file changed False` and `800 0.4 MiB`.

[Control log](scratch/controls.log) · [Mutation log](scratch/proof.log) · [Baseline comparison](scratch/compare.log) · [Independent probes](scratch/review.log)

## Is the feature worth it?

The identity exception is worth keeping. Repository-specific file exceptions have a legitimate use, but this implementation now maintains several competing accounts of where an object occurred.

I would cut file and folder exceptions from the first release. Keep the repository and identity checks, repair redaction and decoding, and bring file exceptions back when one shared path inventory governs current files, history, ranges and tags. If file exceptions must ship now, that shared inventory is the first change I would make.

**Verdict: BLOCK.**

**Not checked:** Linux, Windows, other Python or Git versions, network-backed clones, reflog-only traversal, signature verification, or unrelated selftest groups. I used local synthetic repositories and did not modify `src/`.

END-OF-REVIEW