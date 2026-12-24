# The third public-terms review: what holds (2026-12-23)

The review is `2026-12-23-public-terms-round-3_gpt-6.3-astra.md`, word for word. It read the branch at commit `24d0942` and blocked it: eight P1 findings, five P2, one P3. The reviewed files were the same before and after, by checksum.

**Nothing has been changed in the code.** Whether to fix the feature again or take it out is the owner's decision.

## Run again here

The reviewer's scripts were read, then run on a second copy (macOS, Python 3.13.7, Apple Git 2.54.0). Every example gave the output the report shows, for all thirteen numbered findings and the P3. That confirms what the tool does. The proposed fixes were not tried.

The findings that can be shown without `public_in` were also run on `main` (`4ed7b45`):

| Example | On this branch | On `main` |
|---|---|---|
| A path made of a folder kept from before the range (`uppercase`, the lower-case line) | Found | **Missed.** This branch's second round fixed it |
| The same path when the commit writes its tree's id in upper case (finding 5) | Missed | Missed |
| A message in ISO-8859-1 (`enc`) | Found | **Missed.** This branch's second round fixed it |
| Messages in Shift_JIS, or with bytes that are not valid in the encoding named (finding 8) | Missed | Missed |

So the branch holds repairs to the gate that `main` needs whether or not the feature stays.

## Not done

- Findings 7 and 9 were not compared with `main`.
- No fix has been written, and no control added.
