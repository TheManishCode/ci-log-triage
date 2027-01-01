"""Grouping failures by what they say rather than by the numbers inside them.

A test run that fails forty times over one broken import prints forty errors that differ in a path and a line number. A
signature keeps the words and replaces the parts that vary, so the forty read as one line with a count.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable

_PATH = re.compile(r"(?:/[\w.+@-]+){2,}/?")
_NUMBER = re.compile(r"\b\d+(?:\.\d+)?\b")


def signature(message: str) -> str:
    """The message with the parts that vary between instances replaced by a name."""
    text = _PATH.sub("<path>", message)
    return _NUMBER.sub("<n>", text)


def counts(messages: Iterable[str]) -> list[tuple[str, int]]:
    """(signature, how many times it appeared), most frequent first."""
    tally = Counter(signature(message) for message in messages)
    return sorted(tally.items(), key=lambda item: (-item[1], item[0]))
