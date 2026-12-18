# What was done about the packaging review (2026-12-17)

The review is `2026-12-17-packaging_gpt-6.3-astra.md`. Each finding was checked against the code or by running it before anything was changed. Of nine findings, eight hold in full and one in part; none was rejected. Seven are fixed, two are answered in the README only.

| # | Finding | Holds? | What was done |
|---|---|---|---|
| 1 | The install job fails on the result it expects | Yes. The first CI run on GitHub failed exactly there | Fixed: the exit code is caught, the reason is checked too, and the folder is a new empty one |
| 2 | The headline promises evidence the tool does not establish | Yes. No command ties a review to a gate result or to a commit, or compares vendors | README: the first screen now says what the tool does not tie together, and that the launcher which would is not built. No code change |
| 3 | The gate's check is narrower than "a gate inside the worker's reach is refused" | Yes. Only the work order and the gate program are checked | README: the row says what is refused and what is not. No code change: a gate that is an interpreter plus tests in the worker's folder is a common and legitimate shape |
| 4 | The content gate is not a publication guarantee | In part. ASCII-only case folding was a known limit, stated in a code comment but wrongly in the module's description | The description is corrected; the README row states the limits |
| 5 | The quick start and the reference do not work as written | Yes | README: `--help`, `config show`, a clone line that a shell accepts. The clone line still does not carry the repository's address |
| 6 | Settings accept NaN, and `config show --json` then writes invalid JSON | Yes, reproduced | Fixed: settings layers are read with the strict reader. Control `config/error-project-layer-not-a-number`. Two small reads (the identity file, one flag in `project.json`) still use the standard reader |
| 7 | Generated lane files name a command that does not exist and a document that is not here | Yes | Fixed: the lane description no longer names `harness route`; the lane prompt states the checkpoint's parts itself |
| 8 | `uv pip install --link-mode symlink` breaks the settings | Yes (not reproduced here) | README: a note. The tool's refusal of linked settings files stays |
| 9 | The package's data is chosen by a pattern | Yes | Fixed: the eight files are named one by one |

The README's claims: every correction in the review's table is taken, except two that are left as they are: the selftest's result line still says "exact reason" though the match is "contains", and `docs/COMMANDS.md` still omits some options.

The advice on carrying the controls in an installed copy (one generated archive with a manifest, unpacked to a private temporary folder) is taken as the design. It is not built.

## Run after the fixes

`bin/harness selftest`: 518 pass on Python 3.13.7 and on 3.11.17, macOS. An install of the changed package into a fresh Python 3.11 environment runs `config check` and `registry` from an empty folder. No reviewer has read these fixes.
