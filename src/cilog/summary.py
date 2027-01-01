"""Reading the test runner's own summary, for a log that stops before the marker.

GitHub writes its exit-code marker when the step ends, but a log can be truncated, or read from a step that was cancelled,
and then the only record of what failed is the summary the runner printed: `FAILED tests/test_a.py::test_one - ...`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from cilog.parse import clean

#: `FAILED tests/test_a.py::test_one - AssertionError` and `ERROR tests/test_c.py - fixture 'db' not found`; a run that
#: fails at collection has no failed tests at all, so the second is not optional.
_FAILED = re.compile(r"^(?:FAILED|ERROR)\s+(\S+)(?:\s+-\s+(.*))?$")
_TOTALS = re.compile(r"^(?:\d+ failed|\d+ error)(?:, .*)? in [\d.]+s")


@dataclass(frozen=True)
class Summary:
    """The failed tests a runner named, and the totals line when there is one."""

    failed: tuple[str, ...]
    totals: str


def summary(lines: Iterable[str]) -> Summary | None:
    """The runner's summary when it named at least one failed test, otherwise None."""
    failed: list[str] = []
    totals = ""
    for raw in lines:
        text = clean(raw.rstrip("\n")).strip()
        match = _FAILED.match(text)
        if match:
            failed.append(match.group(1))
            continue
        if _TOTALS.match(text):
            totals = text
    if not failed:
        return None
    return Summary(tuple(failed), totals)
