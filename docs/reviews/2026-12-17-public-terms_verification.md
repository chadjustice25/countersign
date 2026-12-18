# What was done about the public-terms review (2026-12-18)

The review is `2026-12-17-public-terms_gpt-6.3-astra.md`; its reproduction script is `2026-12-17-public-terms_probe.py`. It blocked the first version of the change (a term's `public_in` in the content gate): seven ways were found to get a private hit dropped that the person had not called public. Each finding was run against the first version before anything was changed. All twelve hold, and so does the surviving mutant the review names. None was rejected.

The first version asked "is this place named?" of whatever git listed first, in whatever repository the folder seemed to be. The rework asks the opposite: **anything unsure stays a finding.** The rule is now in the module's description (`harnesslib/content.py`) and in the command's row in `docs/COMMANDS.md`.

| # | Finding | What was done | Controls (in `fixtures/content/`) |
|---|---|---|---|
| 1 | One public path hides every copy of a stored file | A stored file is public only if every path it was ever kept under is named. The paths come from the folders as git stores them, not from git's list, which gives one path and cuts a name at a line break. A file only a tag points at has no path and is never public | `negative-public-stored-copy-elsewhere`, `negative-public-stored-renamed`, `negative-public-path-with-a-line-break`, `negative-public-tag-names-a-file` |
| 2 | One first commit authorizes unrelated history | Nothing is public unless HEAD and every commit read descend from exactly one first commit | `negative-public-other-history`, `negative-public-other-history-checked-out`, `negative-public-two-first-commits`, `negative-public-two-first-commits-both-named` |
| 3 | Two paths that are shown alike once masked became one file | Hits are told apart by their real paths as well as by what is shown | `negative-public-path-shown-alike` |
| 4 | A shallow clone still got exceptions | Nothing is public in a shallow clone | `negative-public-shallow` |
| 5 | `--root` on a folder under the top, or a bare repository, moved the exception | Nothing is public unless the root is the top of a checkout with a work tree | `negative-public-from-a-subfolder`. The bare case has no control; the review's own script shows it kept as a finding |
| 6 | Extra `author`, `committer` or `tagger` lines passed as identities | An identity is only the first such line, and only when it has an identity's form (name, address, time, zone, nothing more). Any other is an ordinary header | `negative-public-second-author-line`, `negative-public-second-author-line-well-formed`, `negative-public-text-after-identity`, `negative-public-second-tagger-line`, `negative-public-second-tagger-line-well-formed` |
| 7 | A folder got a file's exception | A folder's name is public only if every file under it is named | `negative-public-folder-not-its-files`, `positive-public-folder-all-its-files` |
| 8 | The selftest's own leak check could miss a leak | What a `public_in` holds is exempt by its position in a well-formed item, not by its text anywhere; the `<first-commit>` placeholder is swapped only as an item's `repository`; the check reads the layer as it ran | None: this is the selftest itself. The review script's `leak` case catches both injected leaks now |
| 9 | A file called `HEAD` switched valid exceptions off | HEAD is asked as a commit, with the options closed off | `positive-public-file-called-head` |
| 10 | The proof could take an aborted run for a clean one | The proof reads the two output streams apart, and counts a run only if it finished with the expected exit code and result line, ran the same controls as the unmutated copy, and turned something red | The proof script. A simulated exit 3 is now refused |
| 11 | Filtering was quadratic | One pass over the hits | Not measured again |
| 12 | Validation and the description disagreed | The description says lower-case hex. A `where` entry that could never match a path from the top is refused: one that starts or ends with `/`, has an empty, `.` or `..` part, a space at an end, a control character, or text that is not UTF-8 | `error-public-in-where-leaves-the-top`, `error-public-in-where-ends-in-slash`, `error-public-in-repository-upper-case` |
| — | Surviving mutant: a file literally called `commit-identities` was public | That word names the identity lines and never a file | `negative-public-file-called-commit-identities`, `positive-public-path` |

## Found while doing it, not in the review

- **A folder that only a tag holds.** A tag can point at a folder no commit holds. Its names were not read at all, and its files would have counted as standing at the top. Its names are read now, and nothing in it can be public, because a tag gives a folder no path from the top. Controls: `negative-history-name-in-a-folder-a-tag-holds`, `negative-public-folder-a-tag-holds`.
- **Three new controls passed for the wrong reason.** The proof showed it: a mutation that should have turned them red did not. Their crafted commit was a copy of the only commit, so it was a second first commit, and nothing was public there under finding 2's rule, whatever the identity rule said. They now craft a copy of a commit that has a parent.
- **One mutation turned nothing red** (taking the other of two first commits). A control that names both first commits was added; it goes red whichever is taken.

## Run after the rework

| Check | Result |
|---|---|
| `bin/harness selftest content` | PASS, 141 controls (26 added by the rework; the first version had 115) |
| `proofs/content-public-terms-mutations.py` | PASS, 26 mutations: each turns exactly the expected controls red, and none turns nothing red |
| The review's script, rerun against the rework | Every false pass it found is now a finding; its cases that should pass still pass |
| `bin/harness selftest` (everything) | PASS, 558 controls, on Python 3.13.7 and on 3.11.17 |

Python 3.13.7 unless a row says otherwise, git 2.54, macOS. Two of the proof's expected sets depend on which of two fixture commits' names sorts first; the fixtures' fixed dates and identities settle that, and the proof says so beside them.

## Not done

- **No reviewer has read the rework.** The review above read the first version only.
- Nothing was run on Linux or on Windows for this change, and the proof was run on Python 3.13 only. CI runs the selftest on Linux for 3.11 and 3.13 once it is pushed.
- The bare-repository case and the selftest's leak check have no control of their own.
- Network-backed partial clones were not tried (the review did not try them either).
