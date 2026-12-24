#!/bin/sh
# Secret scan of a repository's full history (D75): the backstop for a pre-commit scan that was
# skipped (git commit --no-verify) or never installed. Same .gitleaksignore as the
# pre-commit hook (D47), and a gitleaks of the pinned version. Gate contract (CONTRACTS.md §2): exit 0 PASS, 1 FAIL, 3 ERROR; the last
# line is "PASS|FAIL|ERROR secret-scan: ...". Findings are printed redacted: rule, file, line and
# commit only, never the secret.
#
#   secret-scan.sh install DIR   download the pinned gitleaks (secret-scan.json), check its
#                                SHA-256, put it at DIR/gitleaks (Linux x64, for CI)
#   secret-scan.sh scan [REPO]   scan REPO's full history (default .) with GITLEAKS_BIN, else the
#                                gitleaks on PATH; it must be the pinned version
#
# Overrides, for the controls only: SECRET_SCAN_CONFIG (the pins file), SECRET_SCAN_URL,
# SECRET_SCAN_SHA256.
set -u

here=$(cd "$(dirname "$0")" && pwd)
cfg=${SECRET_SCAN_CONFIG:-$here/secret-scan.json}

error() { echo "ERROR secret-scan: $*" >&2; exit 3; }

pin() {  # pin <dotted.key>: one value from the pins file
  python3 -I -c 'import json,sys
d = json.load(open(sys.argv[1]))
for k in sys.argv[2].split("."):
    d = d[k]
print(d)' "$cfg" "$1" 2>/dev/null || error "cannot read $1 from $cfg"
}

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
  else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

work=$(mktemp -d "${TMPDIR:-/tmp}/secret-scan.XXXXXX") || error "cannot make a temporary directory"
trap 'rm -rf "$work"' EXIT

cmd=${1:-}
case "$cmd" in
install)
  dest=${2:-}
  [ -n "$dest" ] || error "usage: secret-scan.sh install DIR"
  version=$(pin gitleaks.version) || exit 3
  url=${SECRET_SCAN_URL:-$(pin gitleaks.linux_x64.url)} || exit 3
  want=${SECRET_SCAN_SHA256:-$(pin gitleaks.linux_x64.sha256)} || exit 3
  curl -fsSL --max-time 120 -o "$work/gitleaks.tgz" "$url" 2>"$work/curl.err" \
    || error "download failed: $url ($(head -1 "$work/curl.err"))"
  got=$(sha256_of "$work/gitleaks.tgz")
  [ "$got" = "$want" ] || error "checksum mismatch for $url: expected $want, got $got"
  mkdir -p "$dest" && tar -xzf "$work/gitleaks.tgz" -C "$work" gitleaks 2>/dev/null \
    && mv "$work/gitleaks" "$dest/gitleaks" && chmod +x "$dest/gitleaks" \
    || error "the archive from $url has no gitleaks binary"
  echo "PASS secret-scan: gitleaks $version installed at $dest/gitleaks, SHA-256 checked"
  exit 0
  ;;
scan)
  repo=${2:-.}
  git -C "$repo" rev-parse --git-dir >/dev/null 2>&1 || error "$repo is not a git repository"
  bin=${GITLEAKS_BIN:-$(command -v gitleaks || true)}
  [ -n "$bin" ] && [ -x "$bin" ] || error "gitleaks not found: set GITLEAKS_BIN or run 'secret-scan.sh install DIR'"
  version=$(pin gitleaks.version) || exit 3
  have=$("$bin" version 2>/dev/null | tr -d 'v[:space:]')
  [ "$have" = "$version" ] || error "gitleaks $have is not the pinned $version: update $cfg or the binary, so the pre-commit hook and CI agree"
  # "full history" is said only of a history that is all here
  [ "$(git -C "$repo" rev-parse --is-shallow-repository 2>/dev/null)" = false ] \
    || error "$repo is a shallow clone, so its older commits are not here to read: git fetch --unshallow"
  commits=$(git -C "$repo" rev-list --all --count 2>/dev/null) || error "git could not list the commits of $repo"
  [ "$commits" -gt 0 ] || error "$repo has no commit, so nothing was scanned"
  # gitleaks reads REPO/.gitleaksignore itself (control positive-ignored-fingerprint)
  # Without --diff-merges git log shows no change for a merge commit, so what a merge itself adds would go unread.
  # Against the first parent a merge shows all it brought in: a finding from a merged branch is listed for the merge too,
  # and a false positive there needs a line of its own in .gitleaksignore.
  "$bin" git --log-opts="--all --full-history --diff-merges=first-parent" --redact --no-banner --exit-code 10 \
    --report-format json --report-path "$work/report.json" "$repo" >"$work/out.txt" 2>&1
  rc=$?
  case $rc in
  0)
    echo "PASS secret-scan: no leaks in $commits commit(s), full history (gitleaks $version)"
    exit 0
    ;;
  10)
    python3 -I -c 'import json,sys
f = json.load(open(sys.argv[1]))
for x in f[:40]:
    print("  %s %s:%s commit %s" % (x.get("RuleID"), x.get("File"), x.get("StartLine"), (x.get("Commit") or "")[:7]))
rules = sorted({x.get("RuleID") for x in f})
print("FAIL secret-scan: %d finding(s) (rules: %s) in the full history; rotate each secret first, then remove it from history, or add a false positive'"'"'s fingerprint to .gitleaksignore" % (len(f), ", ".join(rules)))' \
      "$work/report.json" >&2 || error "gitleaks found leaks but its report could not be read"
    exit 1
    ;;
  *)
    tail -5 "$work/out.txt" >&2
    error "gitleaks exited $rc"
    ;;
  esac
  ;;
*)
  error "usage: secret-scan.sh install DIR | scan [REPO]"
  ;;
esac
