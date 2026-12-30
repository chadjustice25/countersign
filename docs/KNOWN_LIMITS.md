# Known limits

Faults that outside reviews found between 2026-12-26 and 2026-12-29 and that are not fixed. Each was reproduced, and each needs an unusual setup to be met. Limits that belong to a rule are stated with that rule in [CONTRACTS.md](CONTRACTS.md).

## Content gate

- **A hand-picked index can be passed over.** The gate can PASS a commit that holds a private term when all of these are true: you set `GIT_INDEX_FILE` yourself to a file outside the git folder, you also set `GIT_DIR`, and the hook changes folder before it runs the gate, or `GIT_DIR` is written in another letter case on a disk that ignores case. The commits git makes by itself (`-a`, `-p`, some paths, a merge, an amend) are not affected. Before publishing, run `harness content check --history` from a normal shell: it reads the commits themselves.
- **A path about a thousand folders deep ends in a traceback.** The traceback shows the folder the tool is installed in, which may itself be private. The run does not PASS.
- **A term that looks like the tool's own output can be printed.** Two files whose names read alike once covered are numbered, `(place 1 of 2)`. If one of your terms is exactly such a covered and numbered name, it is shown.

## Lint

Lint checks that a work order written in the plain form agrees with its header. It reads the file's text and is not a Markdown renderer, and it does not defend against an author who sets out to deceive it: whoever writes the order can already put any path in the header. The plain form is in [CONTRACTS.md](CONTRACTS.md) §1.3.

- **A path that only a renderer would hide counts as named.** A backticked path in a link's destination, in an HTML attribute or in a table cell a renderer drops satisfies the "Read first" and "You may change" lists, though a reader sees none. An extra path written so in "You may change" is still refused.
- **Some orders a reader would call right are refused.** A line with an escaped backtick, two backticks together or an odd number of them names nothing, and in "You may change" it is an error. A comment on the same line as a path, or a diagram's `-->` in the same section, hides the path. Fields that share a line with a Status or Branch declaration must be separated by ` · `. In each case the message says what lint could not read.
- **Text inside an HTML block** is read as Markdown: a line there that starts `## ` begins a section for lint, and not for a renderer.
- **A finished order whose gate program is gone still fails,** with `gate-missing`. Only its read-first files are let go.

## Scoreboard and log

- **One person's session split over two log files.** If one session ID was used on two branches with logs of different dates, and a balance was read in the same second as a charge in the other file, that charge is left out.
- **Two people with the same session ID.** The other person's session can read as "current" and be missing from the count of open ones. Balances and usage are still kept apart.
- **Two reset times logged in the same second** for one window, in two sessions of one person: an override can run to the other of the two.
- **A decision record with a `provider` beside its `cost`, and none in it.** The outer one is not a checked field, and the scoreboard uses it. `cost.provider` is the field to write.
- **Absurd amounts.** A cost too large for a floating-point number ends the scoreboard in a traceback; two that add up past the limit print `Infinity`, which is not valid JSON.

## Installing, and the selftest

What a build from a clone and an installed copy's selftest check, in one picture. Each item below is something that leaves out.

```mermaid
flowchart TB
  fx["fixtures/ in a clone<br/>the controls,<br/>as git tracks them"]
  pack{{"The build packs them<br/>into one archive, in a<br/>temporary folder<br/>of its own"}}
  pkg["A wheel or a<br/>source distribution"]
  again{{"The build opens the<br/>finished file again,<br/>and asks git again"}}
  chk{"The same controls,<br/>byte for byte, every<br/>module, and nothing<br/>else unchecked?"}
  stop(["The build stops.<br/>The output folder<br/>is as it was"])
  out["The file is put in<br/>the output folder"]
  inst["An installed copy"]
  st{{"harness selftest there<br/>unpacks the archive into<br/>a private folder, checking<br/>every byte; runs it;<br/>removes the folder;<br/>says where its controls<br/>came from"}}
  fx --> pack --> pkg --> again --> chk
  chk -- "yes" --> out --> inst --> st
  chk -- "no, or it cannot<br/>be checked" --> stop
```

- **A change to the controls in the instant after the build's last check.** A build from a clone checks the finished wheel or source distribution against a pack of `fixtures/` made at that moment and against what git tracks then. A file that changes after that moment is not seen. Build from a checkout nothing else is writing to.
- **A disk that gives a name in another composition than git lists it.** The build compares names as they are spelt, because git can track two names that differ only in how a letter is composed. On a disk that changes the composition, a control whose name has an accented letter stops the build though the checkout is clean. Every control's name is plain ASCII today.
- **What the finished package's metadata says is not checked.** A wheel may hold `harnesslib/` and, in the one `.dist-info` folder named for it, the files setuptools writes there (`METADATA`, `WHEEL`, `RECORD`, `entry_points.txt`, `top_level.txt`, the licence), and nothing else; a source distribution may hold files git tracks and what setuptools writes (`PKG-INFO`, `setup.cfg`, six named files in `countersign.egg-info/`), and nothing from `fixtures/`. The metadata is checked by its file names. What it says, and the `harness` command it declares, are as setuptools made them.
- **The build trusts its own two files.** `setup.py` and `pyproject.toml` are the build's instructions, and an edit to either is an edit to the build. It trusts nothing else: not the rest of the checkout, the output folder, the environment, the command line or a configuration file. What `pyproject.toml` could add that the last check does not look for stops the build all the same: files installed outside the package, a second package, package data at a path outside `harnesslib/`, another command class.
- **A file beside the sources named like a licence stops a wheel build** when git does not track it. Setuptools takes `NOTICE*`, `COPYING*`, `AUTHORS*` and `LICEN[CS]E*` there for licence files and puts them in the wheel's metadata, and the build refuses a wheel that holds one. Move the file away.
- **The build takes no setuptools options.** It takes an output folder, which is what `pip` and `python -m build` give it, makes one package a run (`setup.py bdist_wheel sdist` is refused), and needs setuptools 70.1 or later. A build option passed through `pip --config-settings`, a `setup.py` command other than `bdist_wheel`, `sdist` and the ones a frontend runs, a `setup.cfg` in the checkout, and a `~/.pydistutils.cfg` with settings for a command each stop the build with a line that names the option and where it was set.
- **The build writes in the project's `countersign.egg-info/` folder**, as setuptools does, and nowhere else in the project. It stops unless that is a plain folder holding only the six files setuptools writes there: a link, a hard link or a file of your own in it stops the build, and the answer is to move the folder away. A link put there in the instant between that look and setuptools' writing is written through. Setuptools reads the file list an earlier build left there back in: after a build that stopped over a file a `MANIFEST.in` named, remove that folder as well as the line.
- **A frontend that asks for the metadata alone** names a folder for it. The build makes the metadata in its own folder and copies it there, and stops if that folder already holds `countersign.egg-info` or the `.dist-info` folder: nothing there is replaced.
- **A build that is killed** leaves the folder it worked in, `countersign-build-…`, in the system's temporary folder. Nothing reads it again. Killed in the instant it puts the package in place, it can also leave a `.countersign-….part` file in the output folder: a whole or partial copy of a package that passed the check.
- **A package an earlier build left in the output folder** is left as it was by a later build that stops, and replaced by one that succeeds.
- **The build asks git about its own folder, whatever the environment says.** Every `GIT_` variable is left out, and no hook or file-system monitor is run for the question. Git's settings files (the person's, the machine's, the repository's) are heeded otherwise, so a setting there that changes what `git ls-files` prints changes what the build takes as tracked.
- **Sources without `.git` that lack controls.** A build from a clone stops when a control git tracks is gone. A build from a source download cannot know: it packs what is there, and `harness selftest` in that copy passes on fewer cases. Its result line gives the number.
- **An editable install of a damaged tree.** With an empty `fixtures/` or no `bin/harness` the install succeeds. `harness selftest` is then an ERROR, not a PASS.
- **`pip install --target` into a folder that also holds a package named `fixtures`** and a `bin/harness` can be taken for a checkout, and the selftest then looks for its controls in that package and ends in an ERROR.
