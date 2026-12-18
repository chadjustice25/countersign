<!-- The second outside review of the public-terms change, word for word. Reviewer: GPT-6.3 Astra (Codex, high effort), 2026-12-18; 146,619 tokens, 815 seconds. It read the branch as it stood at commit 534eb01, in a copy without history. Its probe scripts are in 2026-12-18-public-terms-round-2_probes/; the links below to probe.py and the like mean those files. What was done about it: 2026-12-18-public-terms-round-2_verification.md. -->

# Second review of the public-terms change

## Verdict

**Blocked by P1 findings 1–5.** All seven original examples are fixed, but four rules still fail on variants. P1 findings 6–9 also reproduce before this change.

## The seven earlier findings

Run the examples from the review root in Bash. The scripts create disposable repositories and synthetic settings under `scratch/`. “Open” means a variant still breaks the same rule.

```bash
export HOME="$PWD/scratch/home" TMPDIR="$PWD/scratch/tmp"
export HARNESS_CONFIG_HOME="$PWD/scratch/settings" PYTHONDONTWRITEBYTECODE=1
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0
mkdir -p "$HOME" "$TMPDIR" "$HARNESS_CONFIG_HOME"
review_case() { python3 -B "scratch/$1.py" "${@:2}"; }
```

| # | Status | How I checked |
|---|---|---|
| 1 | Open | `review_case probe alias rename newline direct` now fails all four. `review_case edges treezero` still loses the private copy. See 2 and 4 below. |
| 2 | Closed | `review_case probe roots` and `review_case edges refonly baddetach` retained findings for an orphan, remote-tracking branch, unrelated detached HEAD, explicit range and unrelated merge. `review_case second graft` tried grafts and replacements. |
| 3 | Closed | `review_case probe mask` kept both the path and content finding on the unnamed file and exempted two hits on the other. |
| 4 | Open | `review_case probe shallow` gave FAIL, ERROR, FAIL. `review_case edges envshallow` changed FAIL and ERROR to two passes with one environment variable. |
| 5 | Closed | `review_case probe subdir bare` kept findings from the top, a subdirectory and a bare repository. |
| 6 | Open | `review_case probe header` retained all five hits. `review_case more who` and `review_case last malformedfirst` still exempt malformed records. |
| 7 | Open | `review_case probe dirs` now gives PASS, PASS, FAIL. `review_case more narrowed` exempts a folder with an unnamed descendant. |

## New findings

1. **P1 — A range can hide a private child of a public folder.** `harnesslib/content.py:575–579,655–662,711–731`. Run `review_case more narrowed`. Move an existing subtree to `canary77/private`, add `canary77/allowed`, then remove the folder. Allow only the latter file. `--range HEAD~2..HEAD` reports one public hit and passes. The middle commit contains both files. Git omits the reused subtree from the objects it would send, and the walker silently treats it as empty. `review_case second moves` also misses a whole multi-component path with no exemption. Walk each selected commit’s complete tree, loading omitted subtrees by ID. Return ERROR if one cannot be read.

2. **P1 — “Every path ever” is tested only against selected objects.** `harnesslib/content.py:442–460,655,702–715,732–739`. Run `review_case second ranged aliasindex` and `review_case more older`. A side branch stores the same blob under `private`. Full history fails, but `--range HEAD` counts the blob as public. A private-to-public rename in `HEAD~1..HEAD` can omit the blob altogether. With an index-only private copy the unrestricted scan finds the staged file, yet still counts the historical blob as public. Restrict the findings to the requested scope while verifying candidate blob IDs against all reachable paths and the index. Withhold the exception when that evidence is incomplete.

3. **P1 — An incomplete checkout can get exceptions.** `harnesslib/content.py:103–116,603–612,651–654`. Run `review_case edges envshallow`, `review_case second partial2` and `review_case more sparse`. Pointing `GIT_SHALLOW_FILE` at a missing file hides a depth-one clone whose boundary is the actual root. A local filtered clone with a demonstrably missing blob passes both the tree check and a narrow range. Sparse checkout passes with the allowed file absent from disk. Drop `GIT_SHALLOW_FILE` for all Git subprocesses. Enforce the stated full-checkout requirement before allowing exceptions, including sparse and partial checkout detection.

4. **P1 — A zero-padded tree mode loses a private alias.** `harnesslib/content.py:547–559,575–579,721–725`. Run `review_case edges treezero`. A second branch reuses the public `ok` subtree under `private`. Git lists `private/file` for both `40000` and `040000`. The checker fails the first and passes the second because it mistakes the directory for a file and already walked the subtree at its public location. Parse the octal mode and check its type bits, or reject noncanonical trees.

5. **P1 — Malformed lines still qualify as identities.** `harnesslib/content.py:507,517–528,535–543`. Run `review_case more who`. Removing the space before `<` from author, committer or tagger produces Git’s `missingSpaceBeforeEmail` and three checker passes. `review_case second identbad` also passes a NUL in the name. `review_case last malformedfirst` shows that a bare or tab-separated tagger leaves the next line eligible. Require a name/address separator and nonempty fields, reject control bytes, and withhold the exception after a malformed occurrence of that key.

6. **P1 — A private path ending in a slash is almost completely disclosed.** `harnesslib/content.py:707–710`. Run `review_case more masks`. With term `acct/canary77/`, text and JSON print `history path acct/canary77`. The match includes the final slash but the formatter removes it before masking. Mask the original bytes first and remove only a remaining display slash. This was also present before the change.

7. **P1 — An invalid numeric repository value is echoed.** `harnesslib/strictjson.py:20–23`, `harnesslib/config.py:231–232`. Run `review_case second cfg2`. Set term `"987654321"` and repository `987654321e999`. Both formats of `config show content`, `config check content` and `content check` print the entire offending number, including the term. This predates the change. Use a fixed message for numeric overflow in private settings.

8. **P1 — A fake parent header escapes scanning.** `harnesslib/content.py:519–525`. Run `review_case more hiddenparent`. Append `parent ` and a 40-hex private term after the committer. Git lists only the real parent. The checker skips the extra header and passes with zero public hits. Changing the key to `other` fails. Skip only contiguous parent records immediately after the leading tree record. The old code also skipped this case.

9. **P1 — A declared message encoding can hide a private term.** `harnesslib/content.py:241–244,517–529,677–683`. Run `review_case edges encoded`. Git displays the same message with ISO-8859-1 and UTF-8. Only UTF-8 fails. This is an existing byte-matching limitation independent of exceptions. Also scan the message decoded with its declared encoding, keeping the raw scan. Return ERROR if the encoding cannot be handled safely.

10. **P2 — The selftest accepts injected leaks.** `harnesslib/selftest.py:879–895,921–952,1082–1089`. Run `review_case more settingsleak` and `review_case edges invalidwhere`. A literal term `public_in` is dropped as a schema word. A `where` value in a rule missing its repository is exempted. An escaped JSON-only leak of `élève` also passes. Distinguish keys from values, skip only validated rule positions, and check decoded JSON strings as well as raw output.

11. **P2 — Placeholder expansion changes the test input and can write through a link.** `harnesslib/selftest.py:970–972,1044–1065`. Run `review_case more settingsleak` and `review_case last symlink`. Two `term` keys plus a repository placeholder become one key and the fixture passes. A copied symlink rewrites its original target. Reject duplicate keys during expansion and leave malformed inputs intact for the CLI. Write a replacement file in the temporary directory and replace the link itself, or refuse substitution on links.

12. **P2 — Path validation disagrees with fnmatch.** `harnesslib/content.py:138–146,157–165`. Run `review_case second cfg2`, `review_case last extended`, and `review_case edges realpaths`. The check accepts `[z-a]` (matches nothing), `[.][.]/x` and `[/]abc`, plus a C1 control. It rejects `docs[//]README.md`, which matches `docs/README.md`, and the tracked filename ` README.md` with a leading space. The equivalent `[ ]README.md` works. Parse classes before checking path components, reject impossible classes and literal-equivalent paths, and distinguish deliberate whitespace restrictions from impossible paths.

13. **P2 — A second committer has no regression control.** `harnesslib/content.py:526–528`, `proofs/content-public-terms-mutations.py:38–64`. Run `review_case more duplicate` and `review_case mutant`. The real checker reports a second valid committer. Changing `seen.add(key)` to `if key != "committer": seen.add(key)` leaves all 26 mutation anchors intact and passes all 141 controls. Add a child commit with a second well-formed committer, plus this mutation. Bare checkouts and public rules combined with an explicit range also lack dedicated controls.

14. **P2 — A failed baseline can still count as clean.** `proofs/content-public-terms-mutations.py:139–145,155–160`. Run `review_case structural`. In a copy missing only `fixtures/content/positive/`, selftest exits 1 with a structural failure. The proof reports zero red of 140 because there is no `BAD` case line. Require exit 0 and a nonempty inventory for the baseline. Reconcile summary totals and failure counts with the parsed cases for every run.

15. **P2 — The history check duplicates the full path set per matching line.** `harnesslib/content.py:729–739,817–818`. Run `review_case cost`. With one blob, 800 aliases and 800 matching lines, the in-memory probe counted 800 separate path sets and 25.6 MiB peak allocation. Cache one immutable set and display label per blob, and the decision per blob and term. Similarly reuse folder results instead of scanning every file for each folder hit.

16. **P3 — A direct tag on an already public object needs an explicit rule.** `harnesslib/content.py:719–739`. Run `review_case second tagshare` and `review_case last tagdirect`. A blob or subtree reached only through a tag stays private. Tagging the same object already present at a named path passes, even through nested tags. The verification note specifies “only a tag.” Document and test the shared case, or record a pathless occurrence for each direct target if that exposure must stay private.

## Checked and found right

- **Yes, an ordinary repository can pass.** `review_case second real` passed default history and `--range=--all` with five commits, two authors, a merge, annotated and nested tags, the account in `README.md` and `pyproject.toml`, and the name in identities and `LICENSE`. Both runs counted 14 public hits across two terms. Adding a co-author trailer correctly produced a message finding.
- Detached HEAD, linked worktrees, a file named `HEAD`, and a written commit graph worked. The parent rejected an included submodule. Scanning the submodule itself required its own root. Ordinary staged-only and disk-only changes to tracked files remained visible. Untracked files are outside the documented scan.
- Extra headers, signature continuations, tag message text, ref names and ordinary second identities remained findings. Standard malformed rule shapes, wrong types, extra keys, uppercase IDs and empty `where` were rejected. An empty `public_in` grants nothing. Repeated repositories combine their paths. Forty zeros pass the syntax check but cannot authorize a real root.
- The ordinary valid and invalid settings probes found no term, note, repository ID, path pattern or settings directory in output. `public_here` held counts and term numbers. Literal `<first-commit>` terms survived substitution, and the original same-term-as-path leak injection was caught.

## What I ran

Python 3.13.7 and Apple Git 2.54.0 on macOS. I copied the original probe unchanged to [probe.py](probe.py). [baseline.py](baseline.py) reversed the content diff in a disposable copy and reproduced findings 6–9 against both versions. The additional probes are [second.py](second.py), [more.py](more.py), [edges.py](edges.py) and [last.py](last.py). [mutant.py](mutant.py), [structural.py](structural.py) and [cost.py](cost.py) reproduce the control, proof and memory findings.

**141/141 controls passed. All 26 supplied mutations failed exactly the expected controls.** I stopped the serial proof after its clean baseline and ran the full proof with [parallel.py](parallel.py), which schedules the supplied runner in five separate working copies at a time and uses the original comparison code. Run `review_case parallel`. See the [proof log](parallel.log). I tested the additional committer mutation separately against the 141 controls.

## Not checked

Other Python versions, other operating systems, network-backed clones, cryptographic signature verification or unrelated selftest groups. Signature tests used representative raw object text. I treated “full checkout” as excluding sparse and incomplete partial clones, and “every path ever” as independent of the reporting range.
