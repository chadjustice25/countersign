"""Verb dispatch. Only the verbs that are built are listed; the rest are in docs/HARNESS_DESIGN.md §5."""
from __future__ import annotations

import sys
from typing import List

VERBS = {
    "validate": "harnesslib.validate",
    "config": "harnesslib.config",
    "content": "harnesslib.content",
    "gate": "harnesslib.gate",
    "hook": "harnesslib.hook",
    "lint": "harnesslib.lint",
    "log": "harnesslib.log",
    "registry": "harnesslib.registry",
    "scoreboard": "harnesslib.scoreboard",
    "selftest": "harnesslib.selftest",
}


def entry() -> None:
    """The installed command (`harness`, from pyproject.toml); a checkout uses bin/harness."""
    sys.exit(main(sys.argv[1:]))


def main(argv: List[str]) -> int:
    if not argv or argv[0] in ("-h", "--help") or argv[0] not in VERBS:
        print("usage: harness <verb> [args]\nverbs: " + ", ".join(sorted(VERBS)), file=sys.stderr)
        return 0 if argv and argv[0] in ("-h", "--help") else 3
    module = __import__(VERBS[argv[0]], fromlist=["main"])
    return module.main(argv[1:])
