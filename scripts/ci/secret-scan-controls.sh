#!/bin/sh
# Controls for secret-scan.sh (D75): a gate that has only passed is not a gate. Each case asserts
# the exit code and the exact reason. Run locally with the gitleaks the pre-commit hook uses, and
# in CI with the downloaded one (GITLEAKS_BIN). Throwaway repos go in $TMPDIR. The planted key is
# built at run time, so no key-shaped string is ever committed here.
set -u
here=$(cd "$(dirname "$0")" && pwd)
scan="$here/secret-scan.sh"
work=$(mktemp -d "${TMPDIR:-/tmp}/secret-scan-controls.XXXXXX") || { echo "ERROR secret-scan-controls: no temp dir" >&2; exit 3; }
trap 'rm -rf "$work"' EXIT
passed=0; failed=0

check() {  # check <name> <want_exit> <want_text> <command...>
  name=$1; want_rc=$2; want_text=$3; shift 3
  out=$("$@" 2>&1); rc=$?
  last=$(printf '%s\n' "$out" | tail -1)
  if [ "$rc" = "$want_rc" ] && printf '%s' "$last" | grep -qF -- "$want_text"; then
    echo "ok   $name: $last"; passed=$((passed + 1))
  else
    echo "BAD  $name: wanted exit $want_rc and \"$want_text\", got exit $rc: $last"; failed=$((failed + 1))
  fi
}

newrepo() {  # newrepo <dir>: an empty repo with one clean commit
  git init -q "$1" && printf 'hello\n' >"$1/README.md" && commit "$1" "clean"
}
commit() {
  git -C "$1" add -A && git -C "$1" -c user.name=control -c user.email=control@example.invalid \
    -c commit.gpgsign=false commit -q -m "$2"
}

# positive: a clean history passes
newrepo "$work/clean"
check positive 0 "PASS secret-scan: no leaks in 1 commit(s)" "$scan" scan "$work/clean"

# negative: a key committed and then deleted is still found in history
newrepo "$work/leak"
key="AKIA$(LC_ALL=C tr -dc 'A-Z2-7' </dev/urandom | head -c 16)"
printf 'aws_access_key_id = %s\n' "$key" >"$work/leak/config.ini" && commit "$work/leak" "add config"
rm "$work/leak/config.ini" && commit "$work/leak" "remove config"
check negative-key-in-history 1 "FAIL secret-scan: 1 finding(s) (rules: aws-access-token)" "$scan" scan "$work/leak"

# positive: a fingerprint in .gitleaksignore is honoured
fp=$("${GITLEAKS_BIN:-gitleaks}" git --no-banner --redact --exit-code 0 --report-format json \
     --report-path - "$work/leak" 2>/dev/null | python3 -I -c 'import json,sys; print(json.load(sys.stdin)[0]["Fingerprint"])')
printf '%s\n' "$fp" >"$work/leak/.gitleaksignore"
check positive-ignored-fingerprint 0 "PASS secret-scan: no leaks" "$scan" scan "$work/leak"

# negative: a key that only the merge commit itself adds
newrepo "$work/merge"
main=$(git -C "$work/merge" symbolic-ref --short HEAD)
git -C "$work/merge" checkout -q -b side && printf 'side\n' >"$work/merge/side.txt" && commit "$work/merge" "side"
git -C "$work/merge" checkout -q "$main" && printf 'main\n' >"$work/merge/main.txt" && commit "$work/merge" "main"
git -C "$work/merge" merge -q --no-ff --no-commit side >/dev/null 2>&1
printf 'aws_access_key_id = %s\n' "$key" >"$work/merge/config.ini" && commit "$work/merge" "merge side"
check negative-key-in-merge 1 "FAIL secret-scan: 1 finding(s) (rules: aws-access-token)" "$scan" scan "$work/merge"

# errors: the scan could not judge
git init -q "$work/empty"
check error-no-commit 3 "has no commit" "$scan" scan "$work/empty"
git clone -q --depth 1 "file://$work/leak" "$work/shallow"
check error-shallow 3 "is a shallow clone" "$scan" scan "$work/shallow"
mkdir -p "$work/notrepo"
check error-not-a-repo 3 "is not a git repository" "$scan" scan "$work/notrepo"
sed 's/"version": "[^"]*"/"version": "0.0.0"/' "$here/secret-scan.json" >"$work/pins-old.json"
check error-version-not-pinned 3 "is not the pinned 0.0.0" env SECRET_SCAN_CONFIG="$work/pins-old.json" "$scan" scan "$work/clean"
printf 'not a tarball\n' >"$work/fake.tgz"
check error-checksum-mismatch 3 "checksum mismatch" env SECRET_SCAN_URL="file://$work/fake.tgz" "$scan" install "$work/bin"
check error-download-failed 3 "download failed" env SECRET_SCAN_URL="file://$work/missing.tgz" "$scan" install "$work/bin"
[ ! -e "$work/bin/gitleaks" ] || { echo "BAD  install left a binary after a failed check"; failed=$((failed + 1)); }

if [ "$failed" -eq 0 ]; then
  echo "PASS secret-scan-controls: $passed control(s), each with its exit code and reason"; exit 0
fi
echo "FAIL secret-scan-controls: $failed of $((passed + failed)) control(s) wrong" >&2; exit 1
