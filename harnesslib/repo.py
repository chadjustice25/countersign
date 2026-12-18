"""Read-only git queries for resolving repo-relative citations (D23).

The harness never fetches or pulls: git moves files, the harness says which command to run.
Every query is local, so a validation is deterministic and works offline.
"""
from __future__ import annotations

import os
import subprocess
from typing import Dict, Optional, Set, Tuple


def run_git(cwd: str, *args: str) -> Tuple[int, bytes]:
    try:
        p = subprocess.run(["git", "-C", cwd] + list(args), stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    except OSError:
        return 127, b""
    return p.returncode, p.stdout


def find_root(start: str) -> Optional[str]:
    code, out = run_git(start, "rev-parse", "--show-toplevel")
    return out.decode().strip() if code == 0 else None


class Repo:
    def __init__(self, root: str):
        self.root = root
        self._tracked: Optional[Set[str]] = None
        self._upstream: Optional[str] = None
        self._upstream_known = False
        self._commits: Dict[str, bool] = {}

    def tracked(self) -> Set[str]:
        if self._tracked is None:
            _, out = run_git(self.root, "ls-files", "-z")
            self._tracked = {p for p in out.decode("utf-8", "replace").split("\0") if p}
        return self._tracked

    def upstream(self) -> Optional[str]:
        """The remote-tracking ref to compare with: the branch's upstream, else origin/HEAD."""
        if not self._upstream_known:
            self._upstream_known = True
            for ref in ("@{u}", "origin/HEAD"):
                code, out = run_git(self.root, "rev-parse", "--verify", "--quiet", ref)
                if code == 0:
                    self._upstream = out.decode().strip()
                    break
        return self._upstream

    def has_commit(self, sha: str) -> bool:
        if sha not in self._commits:
            code, _ = run_git(self.root, "cat-file", "-e", f"{sha}^{{commit}}")
            self._commits[sha] = code == 0
        return self._commits[sha]

    def commit_has(self, sha: str, path: str) -> bool:
        return run_git(self.root, "cat-file", "-e", f"{sha}:{path}")[0] == 0

    def read(self, path: str, sha: Optional[str] = None) -> Optional[bytes]:
        if sha:
            code, out = run_git(self.root, "show", f"{sha}:{path}")
            return out if code == 0 else None
        try:
            with open(os.path.join(self.root, *path.split("/")), "rb") as fh:
                return fh.read()
        except OSError:
            return None

    def on_disk(self, path: str) -> bool:
        return os.path.isfile(os.path.join(self.root, *path.split("/")))
