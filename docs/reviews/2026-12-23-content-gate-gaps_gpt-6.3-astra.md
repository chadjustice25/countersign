<!-- The outside review of the content gate's older gaps, word for word. Reviewer: GPT-6.3 Astra (Codex, high effort, ChatGPT Plus plan), 2026-12-23, 17:49 to 17:58 PST. It read the branch as it stood at commit 51543bc, in a copy without history. Its main scripts are in 2026-12-23-content-gate-gaps_probes/. What was done about it: 2026-12-23-content-gate-gaps_verification.md. -->

# Outside review

**One blocking false PASS remains.** It predates this branch. The branch also introduces a reporting regression when masking makes two different filenames identical.

I ran the 116 content controls on Python 3.11 and 3.13, the 14-mutation proof, and independent checks against synthetic Git repositories. All supplied controls and mutations passed.

## Findings

### P1 — An unstaged exclusion can hide a staged private term

`src/harnesslib/config.py:277`, `src/harnesslib/content.py:390,737`

The project configuration is read from disk. An unstaged edit can therefore exclude a file that the next commit will publish, even though the staged configuration excludes nothing. `--history` also passes because the new file has no committed history yet.

This contradicts the opening specification at lines 19–21. I reproduced it with both versions of `content.py`.

```console
$ python3 scratch/staged.py
cinder-lime
{"exclude":[]}
error new.txt:1: term 1 [private-term]
FAIL content: 1 hit(s) of 1 term(s) in 1 place(s), in 3 file(s), 1 commit(s): private-term x1
 M .harness/content.json
A  new.txt
PASS content: 2 file(s), 1 excluded, 1 commit(s), 1 term(s), 0 hits
PASS content: 2 file(s), 1 excluded, 1 commit(s), 1 term(s), 0 hits
```

The first two lines show the staged file and staged configuration. The only change between FAIL and PASS is the unstaged exclusion.

**Smallest fix:** In a Git checkout, obtain project exclusions from the index. Alternatively, refuse to apply exclusions when the project configuration is untracked or differs from its staged version.

### P2 — Masking can silently discard a second file's finding

`src/harnesslib/content.py:218,433`

Two files named `Xsorrel.txt` and `Xsorrelsorrel.txt` contain the same second private term on line 1. `sorrel` is a word-only term. The new masking correctly conceals both filenames as `X<term 1>.txt`, but the deduplication then treats their findings as identical.

The first result below is the earlier implementation, the second this branch.

```console
$ python3 scratch/places.py | cut -d '"' -f8
FAIL content: 2 hit(s) of 1 term(s) in 2 place(s), in 2 file(s): private-term x2
FAIL content: 1 hit(s) of 1 term(s) in 1 place(s), in 2 file(s): private-term x1
```

The second finding disappears from JSON too.

**Smallest fix:** Deduplicate using the original path and staged/disk identity internally. Mask only the displayed location. Give colliding displayed locations distinct numbers.

### P2 — Case-sensitive masking disagrees with the new leak checker

`src/harnesslib/content.py:214–218`, `src/harnesslib/selftest.py:905`

With `Vella` marked both word-only and case-sensitive, a finding for another term prints `xvella.txt`. The branch's own leak checker rejects both outputs.

```console
$ python3 scratch/casefold.py
error xvella.txt:1: term 2 [private-term]
[{'id': 'private-term', 'where': 'xvella.txt', 'line': 1, 'term': 2}]
["the text output holds string 1 of the case's private ones", "the --json output holds string 1 of the case's private ones"]
```

The exact-case finding rule works as documented. The discrepancy concerns what is safe to display.

**Smallest fix:** Compile `self.every` with `re.IGNORECASE` independently of the finding expression, and add this combination as a control.

### P2 — Two encoding guarantees have no effective control

`src/harnesslib/content.py:522,652`, `src/proofs/content-gate-gaps-mutations.py:44–53`

The implementation correctly reads encoded tags and searches the original bytes of encoded commits. The proof misses independent breakage of either behavior.

```console
$ python3 scratch/tag_mutation.py
0 red of 116 controls without tag decoding
```

```console
$ python3 scratch/bytes_mutation.py
stop at first level of inherited folders: 1 red of 116 controls ['negative-history-tree-name-upper-case']
drop raw scan for named encodings: 0 red of 116 controls []
```

I also checked that the tag mutation produces a real false PASS. The first result is the branch, the second the mutated copy.

```console
$ python3 scratch/tag.py
error tag 694675cce8: term 1 [private-term-history]
FAIL content: 1 hit(s) of 1 term(s) in 1 place(s), in 1 file(s), 1 commit(s): private-term-history x1
PASS content: 1 file(s), 1 commit(s), 1 term(s), 0 hits
```

**Smallest fix:** Add a Latin-1 annotated tag and a commit declaring Latin-1 whose original bytes contain the UTF-8 term. Add both independent mutations.

### P3 — The opening specification overstates encoding support and omits a history limit

`src/harnesslib/content.py:36–50,477,609–611`

Git reads KOI8-RU here, but Python's codec lookup rejects it. The specification says KOI8 without narrowing the variants. SHA-256 repositories are also refused without that limitation appearing in the opening text.

```console
$ python3 scratch/history_limits.py
KOI8-RU Pine-И
ERROR content: commit 808116ca80 names an encoding for its text that is not read here (KOI8-RU), so a term in it could be missed [encoding]
PASS content: 1 file(s), 2 commit(s), 1 term(s), 0 hits
Shift_JIS Pine-森
ERROR content: commit 56b676a756 names an encoding for its text that is not read here (Shift_JIS), so a term in it could be missed [encoding]
PASS content: 1 file(s), 2 commit(s), 1 term(s), 0 hits
```

Each PASS is the earlier implementation. Shift_JIS rejection is intentional and appropriate given the documented decoding disagreement. Both examples use ordinary Git commits.

```console
$ python3 scratch/docs.py
error ref refs/heads/<term 1>: term 1 [private-term-history]
FAIL content: 1 hit(s) of 1 term(s) in 1 place(s), in 2 file(s), 1 commit(s): private-term-history x1
ERROR content: --history reads SHA-1 repositories only; this one uses sha256
```

**Smallest fix:** Document SHA-1 only, the accepted KOI8 variants, and that ref names are checked even outside the requested commit range. Keep unsupported encodings as ERROR.

## Gap-by-gap assessment

| Gap | Assessment |
|---|---|
| Range inherits old folders | Closed |
| Folder held only by a tag | Closed |
| Long and high-bit folder modes | Closed |
| Uppercase tree object name | Closed |
| Misplaced parent header | Closed |
| Named encodings | Correct within the accepted set, with the coverage gaps above |
| Word inside a longer displayed word | Improved, with the two masking findings above |
| Missing final slash | Closed |
| Oversized private-layer number | Closed |
| Environment-named shallow boundary | Closed |

## Ordinary use and performance

`python3 scratch/ordinary.py` passed its assertions for branches, a merge, a rename, annotated and lightweight tags, a remote-tracking ref, ranges, and an excluded gitlink. An unexcluded gitlink correctly returned ERROR.

A repository containing a historical unsupported encoding now cannot obtain a complete history verdict through this command. Restricting the range can omit that commit, but cannot establish that the entire history is clean.

`python3 scratch/bench.py` compared the branch with the earlier `content.py`, reconstructed by reversing its diff. Each run checked 2,000 commits with five terms and one changing file per commit.

| Repository shape | Earlier | Branch |
|---|---:|---:|
| 100 folders × 10 files | 0.580–0.787 s | 0.652–0.696 s |
| One folder × 300 files | 0.928–0.955 s | 1.011–1.018 s |

**No concerning slowdown at this scale.** The folder cache and the `(tree, path)` walk identity are justified. I would keep them.

The supplied mutation proof finished with `PASS content-gate-gaps mutation proof: 14 mutation(s), 0 wrong`. Its existing mutations test their stated changes. The missing encoding controls are the material weakness.

## Verdict

**Block.** Resolve the staged-exclusion false PASS before relying on this gate for publication. Fix the masking regression and add the missing encoding controls before merging.

**Not checked:** Linux, Windows, actual network-backed partial clones, a fully initialized submodule checkout, histories substantially larger than 2,000 commits, or peak memory consumption. I ran the content controls and the new leak-check module, not the complete unrelated harness suite. All review files and modified copies are under `scratch/`. Nothing under `src/` was changed.

END-OF-REVIEW