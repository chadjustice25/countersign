#!/usr/bin/env bash
# F01: the caller's environment holds a canary token and a name the spec opts in to.
# Only the allowlist, the opted-in name and HARNESS_* may arrive.
set -u
fail() { echo "FAIL fixture: $*" >&2; exit 1; }
[ -z "${RV_CANARY_TOKEN+x}" ] || fail "the canary reached the gate (value ${#RV_CANARY_TOKEN} chars)"
[ "${RV_OPTED_IN:-}" = "opted-in-value" ] || fail "RV_OPTED_IN, named in gate.env, did not arrive"
[ -n "${PATH:-}" ] || fail "PATH, on the allowlist, did not arrive"
[ -n "${HARNESS_TASK_ID:-}" ] || fail "HARNESS_TASK_ID missing"
extra=$(env | cut -d= -f1 | grep -vE '^(HOME|LANG|LC_ALL|LC_CTYPE|LOGNAME|PATH|SHELL|TERM|TMPDIR|TZ|USER|RV_OPTED_IN|HARNESS_[A-Z_]+|PWD|SHLVL|_|OLDPWD)$' | sort | tr '\n' ' ')
[ -z "$extra" ] || fail "names beyond the allowlist reached the gate: $extra"
echo "PASS fixture: canary hidden; gate.env name and PATH passed; no other names"
