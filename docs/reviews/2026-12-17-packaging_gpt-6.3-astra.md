# Outside review of the packaging and the README: GPT-6.3 Astra

- **Run:** 2026-12-17, 22:17 to 23:26 PST. Codex CLI, model `gpt-6.3-astra`, reasoning effort high, on a ChatGPT Plus plan.
- **Given:** a copy of this repository at commit `822b4fb` without its git history, and the changes since the import as one diff.
- **Cost:** 312,202 tokens, 4,139 seconds. Most of the time was a slow connection.
- **Changed no file:** a checksum over the reviewed files was the same before and after; the reviewer wrote only in its own scratch folder.
- **Asked for:** whether the package is complete and behaves like the checkout, whether each README claim is true, whether the CI workflow runs as written, and advice on carrying the controls in an installed copy.

The reply follows, unchanged. What was done about each finding is in `2026-12-17-packaging_verification.md`.

---

# Review of the packaging

## Findings

1. **P1 — The install job fails on the expected result.** `.github/workflows/ci.yml:65`. In the installed environment, `bash -e -c 'harness selftest; test $? -eq 3'` exits **3** before `test` runs. GitHub’s default Linux shell uses `-e`; explicit `shell: bash` does too. Use `rc=0; harness selftest || rc=$?; test "$rc" -eq 3` (tested: **0**). Also check the missing-controls diagnostic so another ERROR cannot pass. Use `cd "$(mktemp -d "$RUNNER_TEMP/check.XXXXXX")"` for a genuinely empty directory. Once controls ship, require a passing installed selftest instead.
2. **P2 — The headline promises evidence the tool doesn’t establish.** `README.md:3`, `pyproject.toml:8`, `harnesslib/gate.py:205`, `harnesslib/rules/evidence-log.json:211`. Run `gate --json` in an uncommitted project, then `log append` the same review twice with identical writer and reviewer providers (`scratch/review.json`). Both appends and validation passed. There is no commit in the gate result, no required review tied to that result, and no vendor comparison. Describe a manually coordinated workflow. If claiming verification, bind the result and review to the tested revision and compare model vendors, not billing providers.
3. **P2 — The gate check is narrower than the advertised trust boundary.** `README.md:14`, `harnesslib/gate.py:321`, `harnesslib/gate.py:354`. From `scratch/`, `pipwheel/bin/harness gate spec.md --worktree worker` passes with `argv=["/bin/sh","check.sh"]`; the worker supplies `check.sh`. Only the resolved spec and executable are checked for containment. Document that the caller must protect the checkout, script, dependencies and interpreter inputs. Show a trusted executable with a separate `--worktree`.
4. **P2 — Content checking is not a publication guarantee.** `README.md:18`, `harnesslib/content.py:199`, `harnesslib/content.py:372`. With personal term `élise`, a tracked `ÉLISE` passed despite the “any letter case” docstring. A tracked literal match under a project exclusion also passed. Specify ASCII-only case folding or implement Unicode matching and matching redaction together. Document exclusions, opt-in history and the need to enforce the verdict before publishing.
5. **P2 — The quick start and reference don’t work as advertised.** `README.md:26`, `README.md:36`, `docs/COMMANDS.md:12`, `docs/COMMANDS.md:42`. `sed -n '26p' README.md | bash -n` reports an unmatched quote. No-argument `bin/harness` lists verbs but exits 3. `config check project` prints a verdict, not sources. The hook path assumes every client has `bin/harness`. Supply a real clone URL, use `--help` and `config show`, and show the installed executable’s absolute path for hooks. Add `log reading`, `log override` and a working first-session example with opt-in, identity, session ID, orchestrator and plan.
6. **P2 — Config can emit invalid JSON on success.** `docs/COMMANDS.md:54`, `harnesslib/config.py:225`, `harnesslib/config.py:436`. With `{"models":{"claude-opus-5-5":{"notes":NaN}}}` in `.harness/registry.json`, `config check registry` passes and `config show registry --json` emits bare `NaN`. Extend `strictjson.loads` to accept the existing duplicate-key hook, reject nonfinite values on input, and use the strict writer. The blanket claim also misses `harnesslib/log.py:131` and `harnesslib/validate.py:352`.
7. **P2 — Generated instructions still require the old lab.** `harnesslib/registry.py:523`, `harnesslib/policy/lane-prompt.md:6`. Run `harness registry sync` and read any generated lane: it names nonexistent `harness route` and requires unavailable `docs/harness/CONTRACTS.md` §4. Remove the route reference and inline the minimum checkpoint instructions.
8. **P3 — Nondefault uv symlink installs break policy loading.** `harnesslib/config.py:255`. `uv pip install --link-mode symlink <wheel>` succeeds, then `config check` and `registry` exit 3 `[layer-link]`. Document default or `--link-mode copy` (tested); keep the committed-layer link check.
9. **P3 — Package selection is broader and noisier than necessary.** `pyproject.toml:16`. Setuptools 84.2.1 warns that `harnesslib.policy` and `harnesslib.rules` are undeclared importable packages. A stray `policy/stray.bak` shipped in a test wheel. Set `include-package-data = false` with explicit `package-data` for the eight assets, or narrow the globs and assert the wheel inventory. No stray file shipped in the supplied snapshot.

## The README, claim by claim

| Lines | Correction or limit |
|---|---|
| 3–5, 14–15 | Findings 2–3. Lint, gate, review and logging are separate calls. Nothing requires that order or verifies subscription access. A normal session has start **and** end records. Validation checks submitted data, not uniqueness or provenance. |
| 7, 29 | No third-party Python runtime imports. Building needs setuptools ≥68; the suite needs Git, POSIX utilities, Bash, executable temporary storage and local binding. With Git absent, `selftest validate-evidence-log` raises `FileNotFoundError`. Three minutes is an unverified estimate. |
| 13 | `lint.py:456` compares selected fields. `lint.py:479` checks for backticks or an exemption, not command validity. Shared ownership normally warns; `--parallel` promotes it to an error, subject to lint policy (`lint.py:518`). |
| 16 | `registry.py:491` reads configuration. Enabling Anthropic in the test layer reported four runnable lanes with `PATH=/usr/bin:/bin`; there is no CLI, sign-in or entitlement probe. |
| 17–18, 36 | Five named configs have three layers. Identity, environment overrides and CLI arguments are separate. `show` or `check --json` gives sources. The term list is hidden and matched paths are masked, but other values are not globally scrubbed: `config show content` printed `violetcanary.txt` from `exclude` with `violetcanary` configured. See finding 4. |
| 19 | 517 cases, not three verdicts per check. `module` has six PASS, one FAIL, no ERROR. Twelve expectations omit `reason_contains`; `selftest.py:1154` uses substring matching when present, despite “exact reason” at line 1248. |
| 21, 26–28, 35–36 | Finding 5. The reference omits options including `--root` and gate `--max-lines`. `docs/COMMANDS.md:44` overgeneralizes: usage can exit 2, hooks use 0/2, JSON has no separate verdict line. uv warned its executable directory was off PATH. |
| 43, 49–53, 55 | Version and fresh 3.11 install confirmed. Single-commit origin, historical full passes, prior OS runs and launcher design cannot be audited here. Linux is configured on push, not demonstrated green. Unknown **keys** such as `project.shraed` can pass; unknown config **names** error. |
| 59 | The last sentence sufficiently locates the records elsewhere. Reviewer independence, triage, unreviewed changes and 82 mutation outcomes remain author reports. Say explicitly “not independently verifiable in this repository” and link immutable evidence when published. |

## Advice on carrying the controls in an installed copy

**Ship one generated ZIP plus an internal manifest.** Keep the editable tree in the checkout. Generate `harnesslib/controls.zip` before both direct-wheel and sdist builds; include it explicitly beside the policy/rule assets. Ensure a wheel rebuilt from the sdist needs neither Git nor the original tree. Generate from a clean, sorted tracked-file list with fixed timestamps; store raw bytes, hashes, executable flags, group/case inventory and relative link targets. Compare against the source in CI: `selftest.py:1226` cannot detect an entirely missing group.

| Setuptools 84.2.1 experiment, sdist → wheel | Observed |
|---|---|
| `fixtures/**/*` with original links | 1,815 files. Missing 180 regular files under dot directories; two extra files through directory aliases; zero links. `build_py.find_data_files` uses recursive `glob` then `os.path.isfile`: `**` skips hidden components, follows directory links and drops dangling links. |
| `MANIFEST.in`: `graft harnesslib/fixtures`, `include-package-data = true`, links removed | All 1,993 regular files and 109 executable flags survived pip and uv here. pip added seven `.pyc` files in seven cache directories; default uv added none. For loose data, prune caches, recreate links and restore exact modes in a private copy. Never chmod every shebang: lint deliberately has non-executable scripts. |
| One ZIP, `include-package-data = false`, explicit `package-data` | Byte-identical archive through sdist and wheel. Recovered every path, file byte, executable flag and all 11 link texts, including nine dangling links. Installed prototype passed all 442 non-log cases. |

The 185 figure counts non-directory paths under dot components, including five links. All seven actual `.py` probes parse; nine `.json` files fail ordinary JSON decoding. A synthetic invalid `.py` still installed with pip 24.0. Cache pollution is real; no current count failure was demonstrated.

Read via `importlib.resources`, unpack once per invocation into a private `TemporaryDirectory`, reject absolute/escaping/duplicate paths and unexpected types, verify hashes, apply recorded modes, then create checked relative links last. Preserve intentional `../` targets inside the fixture root and parents containing only links. Never write in `site-packages`. Use a package child shim calling `cli.entry()` via `sys.executable` (or add `__main__.py` and use `-m harnesslib`). Replace the parent probes at `selftest.py:149` and `:1202`; handle `run_module`’s `PYTHONPATH` at `:713` separately. Its unknown-group probe calls `run_all` in a new process, so initialization only in `main` misses it. Test both artifacts outside the checkout and require the full inventory plus all verdicts.

## Checked and found right

- Direct wheel, sdist and rebuilt wheel contain the same 18 Python files, five policy JSON files, lane prompt and two rules, byte for byte. No checkout launcher, controls, caches or unrelated payload. `cli.py:21` propagates status. `config.py:51`, `registry.py:64`, `validate.py:40` and the selftest policy copies resolve correctly. Only selftest needs the checkout parent today. Installed selftest returned 3 with the intended message.
- Verified both pinned SHAs against GitHub’s `actions/checkout` v7.0.1 and `actions/setup-python` v7.1.0 tag refs, both labels against `actions/runner-images/README.md`, and `-e` against `actions/runner`’s `ScriptHandlerHelpers.cs`. The macOS condition selects manual runs and `v*` tags. The install smoke test alone does not exercise rules or prompt rendering.
- No definite macOS-only suite dependency found. Git identities and signing are handled (`selftest.py:183`, `:1088`, `:1211`); notifications and Keychain are stubbed, swap fixed, Linux zombies handled. No TTY, case-only path collisions or fixed writable `/tmp` path found. Run unprivileged (`registry/error-sync-cannot-remove` uses 0555), with symlinks, executable temp space and ephemeral `127.0.0.1` binds. Real macOS notifications and Keychain access are separate from the stubs.

## What I ran

macOS arm64, Python 3.11.17 and 3.13.7, pip 24.0, uv 0.13.1. `source scratch/env.sh; cd scratch` isolated home, temp and caches. Offline build backend repacked from cached setuptools 84.2.1. Commands grouped by equivalent runs; logs and probes are in `scratch/`.

```text
uv build -o dist src; uv build --wheel -o direct src
  Successfully built direct/countersign-0.1.0-py3-none-any.whl
<venv>/bin/python -m pip install <direct wheel | sdist | ./src>  # separate environments
  Successfully installed countersign-0.1.0
uv pip install --python <venv>/bin/python <direct wheel | sdist | ./src>
  + countersign==0.1.0 (local source or artifact)
uv tool install --python "$PY311" ./src
  Installed 1 executable: harness  (followed by PATH warning)
python3 matrix.py
  7 installations agree; selftest 3 with diagnostic
  Empty / Git project: config check, config show, registry, lint all 0; lint 0 / 1 spec.
  validate --rules evidence-log: no file argument 2; missing 3; valid 0; bad-record-type 1.
  Compared both streams and status, normalizing only the package policy path.
bash claims.sh  # claims.log; installed sync then checkout sync --check
  PASS registry: .claude/agents matches the registry (4 lane file(s)), 6 warning(s)
  PASS validate-evidence-log: 1 file(s), 4 record(s), 0 errors, 0 warning(s)
bash -e -c 'harness selftest; test $? -eq 3'  # original / corrected: 3 / 0
  ERROR selftest: the controls are not part of an installed copy; clone the repository and run `bin/harness selftest` there
python3 transport.py prepare; uv build --python "$PY311" -o <variant>/dist <variant>  # raw, recipe, packed
piprecipe/bin/python -m pip install recipe/dist/*.whl; uv pip install --python uvrecipe/bin/python recipe/dist/*.whl
pippacked/bin/python -m pip install packed/dist/*.whl; python3 transport.py check
  archive round trip: all paths, bytes, executable flags and link texts agree
uv build --python "$PY311" -o prototype packed; trial/bin/python -m pip install prototype/*.whl  # after adding child shim and extraction
  Successfully installed countersign-0.1.0
python bin/harness selftest <group>  # both versions; also trial/bin/harness selftest <group>
  PASS selftest: 23 control(s), each with its verdict and exact reason; hook adapter agreed with the CLI on 22 [timing omitted]
```

## Not checked

The sandbox denied loopback and approval was unavailable. Full 3.13 selftest and 3.11 `selftest log` stopped at `ERROR selftest: cannot open a local port on 127.0.0.1 (Operation not permitted)`. No verdict for the 75 log controls. No hosted workflow, Linux, Windows, older setuptools floor, live provider or private lab verification. The supplied snapshot has no `.git`; file and link counts describe disk, not the Git index.
