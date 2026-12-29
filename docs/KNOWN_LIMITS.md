# Known limits

Faults that outside reviews found on 2026-12-26 and 2026-12-28 and that are not fixed. Each was reproduced, and each needs an unusual setup to be met. Limits that belong to a rule are stated with that rule in [CONTRACTS.md](CONTRACTS.md).

## Content gate

- **A hand-picked index can be passed over.** The gate can PASS a commit that holds a private term when all of these are true: you set `GIT_INDEX_FILE` yourself to a file outside the git folder, you also set `GIT_DIR`, and the hook changes folder before it runs the gate, or `GIT_DIR` is written in another letter case on a disk that ignores case. The commits git makes by itself (`-a`, `-p`, some paths, a merge, an amend) are not affected. Before publishing, run `harness content check --history` from a normal shell: it reads the commits themselves.
- **A path about a thousand folders deep ends in a traceback.** The traceback shows the folder the tool is installed in, which may itself be private. The run does not PASS.
- **A term that looks like the tool's own output can be printed.** Two files whose names read alike once covered are numbered, `(place 1 of 2)`. If one of your terms is exactly such a covered and numbered name, it is shown.

## Lint

- **Two Status lines.** Lint reads the first `**Status:**` line of a work order and does not see a second one that contradicts it. An order whose header and first Status line say `merged` passes with a later line that says `open`, and its missing read-first files are not asked for.
- **A read-first entry that could never be a file,** such as one that holds a NUL character, passes in a finished order.
- **The read-first check on the prose searches the raw text.** A path inside an HTML comment counts as named. A path written with a space inside its backticks does not.
- **A finished order whose gate program is gone still fails,** with `gate-missing`. Only its read-first files are let go.

## Scoreboard and log

- **One person's session split over two log files.** If one session ID was used on two branches with logs of different dates, and a balance was read in the same second as a charge in the other file, that charge is left out.
- **Two people with the same session ID.** The other person's session can read as "current" and be missing from the count of open ones. Balances and usage are still kept apart.
- **Two reset times logged in the same second** for one window, in two sessions of one person: an override can run to the other of the two.
- **A decision record with a `provider` beside its `cost`, and none in it.** The outer one is not a checked field, and the scoreboard uses it. `cost.provider` is the field to write.
- **Absurd amounts.** A cost too large for a floating-point number ends the scoreboard in a traceback; two that add up past the limit print `Infinity`, which is not valid JSON.

## Installing, and the selftest

- **A change to the controls in the instant after the build's last check.** A build from a clone checks the finished wheel or source distribution against a pack of `fixtures/` made at that moment and against what git tracks then. A file that changes after that moment is not seen. Build from a checkout nothing else is writing to.
- **A disk that gives a name in another composition than git lists it.** The build compares names as they are spelt, because git can track two names that differ only in how a letter is composed. On a disk that changes the composition, a control whose name has an accented letter stops the build though the checkout is clean. Every control's name is plain ASCII today.
- **The finished package's metadata is not checked.** A wheel may hold `harnesslib/` and its `.dist-info` folder and nothing else; a source distribution may hold files git tracks and what setuptools writes (`PKG-INFO`, `setup.cfg`, the `.egg-info` folder), and nothing from `fixtures/`. What the metadata says, and the `harness` command it declares, are as setuptools made them.
- **After a build that was killed, the next one stops.** Setuptools copies into the folder it puts a package together in without clearing it, and removes the folder afterwards. So where that folder is there already and not empty, the build stops and names it; for a wheel, `rm -r build` clears it. The same holds for a folder named with `--bdist-dir`.
- **A package an earlier build left in the output folder** stays there when a later build stops before it makes one. The build removes the package it has just made and found wrong, and no other.
- **The build asks git about its own folder, whatever the environment says about where a repository is** (`GIT_DIR`, `GIT_INDEX_FILE` and six more). Git's other settings from the environment and from the person's own configuration are heeded.
- **Sources without `.git` that lack controls.** A build from a clone stops when a control git tracks is gone. A build from a source download cannot know: it packs what is there, and `harness selftest` in that copy passes on fewer cases. Its result line gives the number.
- **An editable install of a damaged tree.** With an empty `fixtures/` or no `bin/harness` the install succeeds. `harness selftest` is then an ERROR, not a PASS.
- **`pip install --target` into a folder that also holds a package named `fixtures`** and a `bin/harness` can be taken for a checkout, and the selftest then looks for its controls in that package and ends in an ERROR.
