"""The gate result contract (docs/harness/CONTRACTS.md §2.2, §2.3): exit codes and the result line.

Exit codes: 0 PASS, 1 FAIL, 3 ERROR; any other code is FAIL, recorded with the code (D15),
unless the spec's gate.exit_map translates it (D43, applied in gate.py).
Result line, the last line a gate prints: `PASS|FAIL|ERROR <gate-name>: <text>`.
Legacy forms `OK(<name>): <text>` and `FAIL(<name>): <text>` (checks/*.sh) are accepted
until those gates are rewritten.
"""
from __future__ import annotations

import re
from typing import List, NamedTuple, Optional

PASS, FAIL, ERROR = 0, 1, 3
NAMES = {PASS: "PASS", FAIL: "FAIL", ERROR: "ERROR"}
CODES = {name: code for code, name in NAMES.items()}

RESULT_RE = re.compile(r"^(PASS|FAIL|ERROR) ([A-Za-z0-9][A-Za-z0-9._/-]*): (.+)$")
LEGACY_RE = re.compile(r"^(OK|FAIL)\(([^()\s]+)\): (.+)$")
MAX_REASON = 300
MAX_DETAIL = 40


class ResultLine(NamedTuple):
    verdict: str  # PASS, FAIL or ERROR
    gate: str
    text: str
    legacy: bool

    def __str__(self) -> str:
        return f"{self.verdict} {self.gate}: {self.text}"


def parse(line: str) -> Optional[ResultLine]:
    line = line.rstrip("\r\n")
    m = RESULT_RE.match(line)
    if m:
        return ResultLine(m.group(1), m.group(2), m.group(3), False)
    m = LEGACY_RE.match(line)
    if m:
        return ResultLine("PASS" if m.group(1) == "OK" else "FAIL", m.group(2), m.group(3), True)
    return None


def verdict_of_code(code: int) -> str:
    return NAMES.get(code, "FAIL")


def clip(text: str, limit: int = MAX_REASON) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


# A finding's id as the harness's own result lines carry it: `[pin-mismatch]` after a message, or
# `pin-mismatch x2` in a count of findings. Hyphenated, so a word of the message is not taken for
# one; an id without a hyphen would be listed here (there is none today, LF-2):
# a new one goes in this list.
SINGLE_WORD_IDS: tuple = ()
_ID = r"(?:[a-z][a-z0-9]*(?:-[a-z0-9]+)+" + "".join("|" + w for w in SINGLE_WORD_IDS) + r")"
FINDING_ID = re.compile(r"\[" + _ID + r"\]|\b" + _ID + r" x[0-9]+\b")


def clip_ids(text: str, limit: int = MAX_REASON) -> str:
    """clip, keeping every finding id the cut would lose: they are put after the "...", in order.

    A result line is read for its ids (a control, a person scanning for `layer-link`), and a
    long path in the message would otherwise push them past the cut."""
    if len(text) <= limit:
        return text
    found = [(m.end(), m.group(0)) for m in FINDING_ID.finditer(text)]

    def tail_for(head_len: int) -> str:
        lost: List[str] = []
        for end, token in found:
            if end > head_len and token not in lost:
                lost.append(token)
        out = ""
        for n, token in enumerate(lost):  # at most half the line; the rest are counted
            if len(out) + 1 + len(token) > limit // 2:
                return out + f" (+{len(lost) - n} more)"
            out += " " + token
        return out

    head_len = limit - 3
    while True:  # the tail's room shortens the head, which can lose one more id: until it settles
        tail = tail_for(head_len)
        fits = limit - 3 - len(tail)
        if fits >= head_len:
            return text[:head_len] + "..." + tail
        head_len = fits


SIGNATURE_STRIP = [  # (pattern, stand-in): what varies between runs of the same failure (D39)
    (re.compile(r"(?:[A-Za-z]:)?(?:[\\/][\w.@+-]+){2,}"), "<path>"),
    (re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[T ][\d:.]+(?:Z|[+-]\d{2}:?\d{2})?)?"), "<time>"),
    (re.compile(r"\b0x[0-9a-fA-F]+\b"), "<addr>"),
    (re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,64}\b"), "<hash>"),
    (re.compile(r"\b\d+(?:\.\d+)?\s?(?:ms|s|sec|seconds|minutes)\b"), "<duration>"),
    (re.compile(r"(?:\bline |:)\d+(?::\d+)?\b"), "<line>"),
]


def normalize_reason(reason: str) -> str:
    """A failure's reason with paths, times, addresses, hashes, durations and line numbers replaced.

    Counts are kept: "2 of 14 failed" and "3 of 14 failed" are different errors."""
    text = reason
    for pattern, stand_in in SIGNATURE_STRIP:
        text = pattern.sub(stand_in, text)
    return " ".join(text.split())


def signature(gate: Optional[str], verdict: Optional[str], reason: Optional[str]) -> str:
    """16 hex characters naming a failure: equal signatures are the same error (D39)."""
    import hashlib

    key = "\n".join([gate or "", verdict or "", normalize_reason(reason or "")])
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def find_last(lines: List[str]) -> Optional[int]:
    """Index of the last line that parses as a result line, or None."""
    for i in range(len(lines) - 1, -1, -1):
        if parse(lines[i]):
            return i
    return None
