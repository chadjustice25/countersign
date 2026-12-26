set -eu
scan=$PWD/src/scripts/ci/secret-scan.sh
export GIT_AUTHOR_NAME=Plum GIT_AUTHOR_EMAIL=plum@example.invalid GIT_COMMITTER_NAME=Plum GIT_COMMITTER_EMAIL=plum@example.invalid
key="AKIA$(LC_ALL=C tr -dc 'A-Z2-7' </dev/urandom | head -c 16)"
for mode in add type; do
 cd "$(mktemp -d "$TMPDIR/merge.XXXXXX")"
 git init -qb main
 echo clean > seed
 if test "$mode" = type; then ln -s seed cloud.ini; fi
 git add -A && git commit -qm seed
 git checkout -qb other
 echo other > other && git add -A && git commit -qm other
 git checkout -q main
 echo main > main && git add -A && git commit -qm main
 git merge --no-ff --no-commit other >/dev/null 2>&1
 if test "$mode" = type; then unlink cloud.ini; fi
 printf 'aws_access_key_id = %s\n' "$key" > cloud.ini
 git add -A && git commit -qm merged
 echo "parents $(git show -s --format=%P HEAD | wc -w | tr -d ' ')"
 git diff --name-status HEAD^ HEAD -- cloud.ini
 "$scan" scan . 2>&1 | tail -1
done
