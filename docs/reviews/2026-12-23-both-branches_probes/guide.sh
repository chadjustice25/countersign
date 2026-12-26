set -e
export PATH="$PWD/src/bin:$PATH"
doc=$PWD/src/docs/GUIDE.md
export HOME=$(mktemp -d "$TMPDIR/home.XXXXXX")
cd "$HOME"
export GIT_AUTHOR_NAME=Plum GIT_AUTHOR_EMAIL=plum@example.invalid GIT_COMMITTER_NAME=Plum GIT_COMMITTER_EMAIL=plum@example.invalid
sed -n '47,48p;54,98p;104,133p' "$doc" | bash -e
git -C hello log --oneline -5
