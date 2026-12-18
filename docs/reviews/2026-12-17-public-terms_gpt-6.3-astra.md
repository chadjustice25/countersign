# Outside review of the public-terms change: GPT-6.3 Astra

- **Run:** 2026-12-17, 23:27 to 23:33 PST. Codex CLI, model `gpt-6.3-astra`, reasoning effort high, on a ChatGPT Plus plan.
- **Given:** a copy of this repository at the first version of the change (a term's `public_in` in the content gate), without git history, and the change as one diff.
- **Cost:** 101,099 tokens, 342 seconds.
- **Changed no file:** a checksum over the reviewed files was the same before and after; the reviewer wrote only in its own scratch folder. Its reproduction script is kept beside this file as `2026-12-17-public-terms_probe.py`.
- **Verdict:** block the change. Seven ways were found to get a private hit dropped that the person had not called public.

The reply follows, unchanged.

---

# Review of the public-terms change

## Findings

**Block release.** The checker returns PASS with private hits still present. Run these reproductions from the review root with the [probe script](probe.py). It creates disposable repositories and synthetic settings under `scratch/`.

```sh
review_case() { python3 -B scratch/probe.py "$@"; }
```

1. **P1 · One public path hides every copy of a historical blob.** `harnesslib/content.py:570–573,595–598`. `review_case alias rename newline direct` gives four false passes. Commit identical files `A` and `Z`, remove `Z`, allow only `A`. Git lists the blob once under `A`. Renaming a private file to an allowed name has the same effect. Git also truncates a name at LF, and a tag pointing straight to a blob supplies an empty name that matches `*`. Read each blob once, associate it with every full path from the raw trees, and retain findings for unapproved or unknown locations.

2. **P1 · One root authorizes unrelated history.** `harnesslib/content.py:525–536,566,695–696`. `review_case roots` puts a matching author and README only on an orphan branch. With the authorized branch checked out, both default history and `--range other` pass. Merging the authorized branch into the other repository also clears the working file. Require one verified root for the checkout and verify the ancestry of the history being exempted. Withhold exceptions when roots differ or are ambiguous.

3. **P1 · Masking collapses private and public files before filtering.** `harnesslib/content.py:439–440,696–697`. `review_case mask` tracks `aaa` and `aaaa`, each containing `aaa`. Allow only `aaaa` for term `aaa`. Both names display as `<term 1>`. The last entry wins for both path and content, yielding PASS. Include the raw `h.place` in the deduplication key and keep it out of output.

4. **P1 · Shallow checkouts still get exceptions.** `harnesslib/content.py:525–529,562–565`. `review_case shallow` returns PASS without `--history` in two depth-one clones, including one whose boundary is the genuine configured root. Only history checks reject shallow clones. Require a successful `rev-parse --is-shallow-repository` returning `false` before granting any exception.

5. **P1 · Changing the scan directory moves the exception.** `harnesslib/content.py:286–301,399–404,528,662`. `review_case subdir bare` allows only `README`. The same `private/README` fails from the checkout root and passes with `--root private`. History still uses the repository path. Even an ordinary file inside a bare Git directory gets exempted. Match against checkout-relative paths, including the subdirectory prefix, and disable exceptions when no worktree was identified.

6. **P1 · Extra headers masquerade as identities.** `harnesslib/content.py:481–488,592–594,602–608`. `review_case header` appends a second `author`, `committer` or `tagger` header containing only the term. Each passes, as does junk after an author's timezone. These are malformed raw objects Git can read. Grant the exception only to structurally valid identity records in their expected positions. Scan malformed, duplicate and trailing data as ordinary headers.

7. **P1 · A directory gets a file's exception.** `harnesslib/content.py:614–620`. `review_case dirs` commits `canary77/file` and removes it. Allowing only `canary77` then hides the historical path because the folder match suppresses checking the child. Conversely, `canary77/*` fails history while the file is present. Decide on full file paths before grouping repeated folder findings.

8. **P2 · The selftest can miss a real leak.** `harnesslib/selftest.py:921–939,1009–1017,1033–1039`. `review_case leak` injects the term into text and JSON. The control catches both until the identical string appears in `where`. The global subtraction even exempts the malformed repository value in `error-public-in-not-a-repository`. Separately, a literal term `<first-commit>` is silently rewritten and missed. Always preserve private occurrences, exempt only known schema text, and substitute only an exact repository placeholder for a unique root. Check the actual substituted layer.

9. **P2 · A file named HEAD disables valid exceptions.** `harnesslib/content.py:528`, `harnesslib/selftest.py:1014`. `review_case ambiguity` reports an allowed README because Git treats HEAD as ambiguous. Append `--` after `HEAD` in both commands.

10. **P2 · The proof can mistake an aborted run for a clean baseline.** `proofs/content-public-terms-mutations.py:45–47,54–63`. `review_case proof` simulates exit 3 with no controls. The parser returns the empty failure set. Require the expected exit status, completion summary and same control inventory on every run.

11. **P2 · Filtering is quadratic.** `harnesslib/content.py:696–697`. `review_case perf` measured 0.19, 0.76 and 3.05 seconds for just the membership filter at 10k, 20k and 40k public hits. Partition hits in one pass.

12. **P3 · Validation and documentation disagree.** `harnesslib/content.py:20–22,88,133–141,223–224`. `review_case cases cfg` shows that “40 hex digits” requires lowercase. Empty `public_in` grants nothing, repeated repositories union their places, and duplicate patterns are harmless. Impossible paths such as `../A`, `A/` and NUL pass validation. Document lowercase and union behavior, reject unusable patterns, and spell out that `*` crosses folders.

## Checked and found right

- No direct term, note, settings path or nested rule disclosure in the tested CLI text or JSON, including malformed rules and `config show/check content`. `public_here` carries counts and term numbers. The leak in finding 8 was deliberately injected.
- Wrong types, booleans, abbreviated IDs, empty `where`, blanks and leading slashes were rejected. The pre-change copy fails closed with `bad-term` and lists the older allowed keys. It gives no upgrade hint.
- Ordinary wrong repositories and non-Git folders kept findings. Detached HEAD and linked worktrees honored the correct root. Missing history in a local partial clone returned ERROR.
- Staged content differing from disk, overlapping terms, ref names, ordinary other headers, and identity-looking commit and tag messages stayed private where required. Matching is case-sensitive, `./` is literal, and the exact token `commit-identities` never grants file access.

## What I ran

Python 3.13.7 and Git 2.54.0. [All 115 controls passed](content.log). [All six mutations failed exactly the predicted controls](proof.log). They test useful boundaries around repository, place, message, tagger and term isolation. None of the 14 new controls puts the term in a **file path** or combines a public rule with a shallow clone, multiple roots or a shared historical blob. Removing `w != IDENTITIES and` at `content.py:539` also [passed all 115](verified.log), allowing a file literally named `commit-identities`. Add that negative control, a positive path control, and regressions for the false passes above.

```sh
export TMPDIR="$PWD/scratch/tmp" HOME="$PWD/scratch/home" PYTHONDONTWRITEBYTECODE=1
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0
python3 bin/harness selftest content
python3 proofs/content-public-terms-mutations.py
python3 -B scratch/probe.py
python3 -B scratch/probe.py mutant
```

`CHANGE.diff` omits the fixture changes. I ran the fixtures in the supplied tree, including the updated wording in `fixtures/content/error-bad-term-key/expect.json:1`.

## Not checked

Python 3.11–3.12, Windows, network-backed partial clones and unrelated selftest groups. I interpreted path rules as relative to the repository root and ambiguous ancestry as private.
