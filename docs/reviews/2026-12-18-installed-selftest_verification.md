# The outside review of the installed selftest, which did not finish (2026-12-18)

The change under review lets an installed copy run its controls: the build packs `fixtures/` into `harnesslib/controls.zip`, and `harness selftest` in an installed copy unpacks that and runs from it (`harnesslib/controls.py`, `setup.py`, `proofs/`).

## What happened

- **Reviewer:** GPT-6.3 Astra through Codex, high effort, on 2026-12-18. It read a copy of the branch at commit `07b43f0`, without history.
- **It was stopped by its vendor's own safety filter** after 104 seconds and 50,300 tokens, before it wrote a report. The request was not reworded and sent again.
- **So this change has had no finished outside review.** What follows comes from reading the one probe script the reviewer had written and run before it was stopped (`2026-12-18-installed-selftest_probe.py`, unchanged), and running it again here.

## What its probe showed, and what was done

| # | What the probe showed | What was done | Controls (in `fixtures/module/`) |
|---|---|---|---|
| 1 | Two entries whose paths differ only in letter case were both taken. On a disk that ignores case, as a Mac's does by default, the second lands on the first: a link written under one spelling could then be followed by a file written under the other, to a place outside the unpack folder | Two paths that are one name on some disk are refused: compared with case folded and with letters composed one way, for whole paths and for every folder above them. Packing refuses what unpacking would. A folder is made one part at a time and never through a link | `negative-controls-names-differ-in-case`, `-folders-differ-in-case`, `-names-differ-in-composition`, `-link-under-other-spelling`, `-pack-names-differ-in-case`, `-folder-through-a-link` |
| 2 | An encrypted member ended in a Python traceback, not a refusal | A member that is compressed or encrypted is refused before anything is read: the build stores each one as it is | `negative-controls-member-encrypted`, `negative-controls-member-compressed` |
| 3 | A member with a compression method Python does not know ended in a traceback | The same check, and the errors the zip reader raises for it are caught | the two above |
| 4 | A manifest nested too deep ended in a traceback | Refused, as any manifest that cannot be read is | `negative-controls-manifest-nested-deep` |
| 5 | (Tried, and already refused) a `size` of `true` | Nothing to change; it had no control, and has one now | `negative-controls-size-true` |

Still taken, and left so: an archive in the zip64 form, one with a comment, one with bytes before or after it, and one whose header disagrees with its directory about a size or a checksum the reader does not use. Each member's content is checked against the manifest's SHA-256 and size whatever the zip's own fields say. The module's description says the checks are against a damaged or wrongly built archive, not a hostile one.

## Found while doing it

- **One older check could no longer be shown to matter.** Once packing checked its own manifest, the folder listing's check that a link stays inside was covered twice, and the proof's mutation of it turned nothing red. The listing is also what a comparison of two folders reads, so it has a control of its own now (`negative-controls-list-link-outside`).
- **The proof could take a failed run for a clean one.** The selftest also fails for what is no control's doing, such as a group with no `positive/` case, and then prints no `BAD` line. The proof now holds the selftest's own count of controls run and wrong against the lines it printed. This was found by the second review of the public-terms change, in that change's proof, and applies here in the same way.

## Run after the fixes

| Check | Result |
|---|---|
| `bin/harness selftest`, macOS, Python 3.13.7 | 572 controls pass (561 before: ten for the table above, one for the listing) |
| `proofs/installed-copy.py`, Python 3.13.7 and 3.11.17 | an installed copy runs the checkout's 572 controls with the same verdicts |
| `proofs/controls-archive-mutations.py` | 50 mutations (40 before), each turns the expected controls red, 0 wrong |
| The repository's real `fixtures/` | packs and unpacks with no difference; no path in it is non-ASCII or differs from another only in case |

Not run: Linux and Windows (CI runs Linux on the push).

## Never reviewed

The reviewer was stopped before it reached most of what it was asked: the build's variants (wheel, source distribution, a wheel built from one, an editable install), the differences between a run from a checkout and from an installed copy, the two proofs themselves, and the fixes above.
