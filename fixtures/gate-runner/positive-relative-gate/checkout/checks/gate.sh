#!/usr/bin/env bash
# The checkout's gate (D53): it must run, with the worktree as its working directory.
[ -f marker.txt ] || { echo "FAIL fixture: cwd is not the worktree: $(pwd)" >&2; exit 1; }
echo "PASS fixture: the checkout's gate ran from checks/gate.sh, in the worktree"
