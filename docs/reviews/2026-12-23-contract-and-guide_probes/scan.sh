set -eu
scan="$PWD/src/scripts/ci/secret-scan.sh"
hook="$PWD/src/scripts/git-hooks/pre-commit"
base=$(mktemp -d "$TMPDIR/check.XXXXXX")
mkdir "$base/pond"
cd "$base/pond"
git init -qb pond
git config user.name Pavo
git config user.email pavo@reed.invalid
commit(){ git add -A; git commit -qm "$1"; }
probe(){ rc=0; "$@" >../scan.out 2>&1 || rc=$?; echo "$rc $(head -1 ../scan.out)"; if [ "$rc" = 1 ]; then tail -1 ../scan.out; fi; }
echo empty
probe "$scan" scan .
echo green > reed; commit base
probe env GITLEAKS_BIN=/missing "$scan" scan .
probe env PATH=/usr/bin:/bin "$hook"
mkdir ../bin
printf '%s\n' '#!/bin/sh' 'if [ "$1" = version ]; then echo 0.0.0; else echo "stub $1"; fi' > ../bin/gitleaks
chmod +x ../bin/gitleaks
probe env PATH="$base/bin:$PATH" "$hook"
probe env PATH="$base/bin:$PATH" "$scan" scan .
echo merge
git checkout -qb bud
echo bud > bud; commit bud
git checkout -q pond
echo blue > reed; commit blue
git merge --no-ff --no-commit bud 2>/dev/null
plant(){ printf 'aws_access_key_id = AKIA%s\n' "$(LC_ALL=C tr -dc 'A-Z2-7' </dev/urandom | head -c 16)" > "$1"; }
plant cloud.ini
git add cloud.ini
probe "$hook"
commit join
git rev-list --all --count
GIT_TRACE="$base/trace" probe "$scan" scan .
grep 'built-in: git log' ../trace | tail -1
GIT_TRACE="$base/trace2" probe gitleaks git --log-opts="--all --full-history --diff-merges=first-parent" --no-banner --redact --exit-code 10 --report-format json --report-path ../out.json .
grep 'built-in: git log' ../trace2 | tail -1
python3 -c 'import json;print([(v["File"],v["RuleID"]) for v in json.load(open("../out.json"))])' 
echo side-branch
git checkout -qb sprout
plant seed.ini; commit side
git checkout -q pond
probe "$scan" scan .
git checkout -q sprout
echo gone >seed.ini; commit gone
probe "$scan" scan .
echo shallow; mkdir ../pool
cd ../pool
git init -qb pool
git config user.name Pavo
git config user.email pavo@reed.invalid
plant seed.ini; commit seed
echo gone >seed.ini; commit gone
probe "$scan" scan .
git rev-parse HEAD >.git/shallow
git rev-parse --is-shallow-repository
probe "$scan" scan .
