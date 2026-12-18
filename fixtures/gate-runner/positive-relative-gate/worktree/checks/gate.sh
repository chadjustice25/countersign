#!/usr/bin/env bash
# The worktree's copy, which a worker can edit: the runner must never run it.
echo "FAIL fixture: the worktree's copy of checks/gate.sh ran" >&2
exit 1
