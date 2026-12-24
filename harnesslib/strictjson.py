"""JSON as the standard defines it: no NaN, no Infinity, no number too large to be finite (I03, RV).

Python's json module reads `NaN`, `Infinity` and `-Infinity` as an extension, and reads
`1e999` as infinity; it also writes them back out. A non-finite number passes every
`minimum` and `maximum` comparison (NaN compares false both ways), so it would slip past the
rule engine and into the evidence log. Every place the harness reads JSON that a person or a
worker wrote uses `loads` here, and every place it writes a record uses `dumps`.
"""
from __future__ import annotations

import json
import math
from typing import Any

MAX_DEPTH = 100  # settings are a few levels deep; Python's own limit differs by version and ends in a traceback


class TooDeep(ValueError):
    """Lists and objects nested past MAX_DEPTH."""


def shallow(text: str) -> None:
    """Raise TooDeep when text nests past MAX_DEPTH. Reads no further than brackets and strings, and does not recurse."""
    depth, quoted, skip = 0, False, False
    for c in text:
        if skip:
            skip = False
        elif quoted:
            skip, quoted = c == "\\", c != '"'
        elif c == '"':
            quoted = True
        elif c in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise TooDeep(f"it is nested more than {MAX_DEPTH} levels deep")
        elif c in "]}":
            depth -= 1


class TooLarge(ValueError):
    """A number written out that no float can hold. Its message repeats the number as written."""


def _no_constant(name: str) -> Any:
    raise ValueError(f"{name} is not a JSON number")


def _finite(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise TooLarge(f"{text} is too large to be a finite number")
    return value


def loads(text: str, object_pairs_hook: Any = None) -> Any:
    """json.loads, refusing NaN, Infinity and numbers that overflow to infinity (ValueError)."""
    return json.loads(text, parse_constant=_no_constant, parse_float=_finite, object_pairs_hook=object_pairs_hook)


def dumps(obj: Any, **kwargs: Any) -> str:
    """json.dumps, refusing to write a non-finite number (ValueError)."""
    return json.dumps(obj, allow_nan=False, **kwargs)
