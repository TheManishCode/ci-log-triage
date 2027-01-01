"""Finding the line that says what went wrong when the log did not mark it.

Not every tool writes `##[error]`: a Playwright run prints its own `Error:` line and GitHub marks only the step's exit
code afterwards. Measured on a real failed job, that is the common case, and the marker alone says nothing a reader did
not already know. The first reason is the one reported: later lines are usually consequences or notes about where the
report was written.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from cilog.parse import clean
from cilog.triage import ERROR_MARKER, Failure

#: Lines a failing tool writes to say why. Narrow on purpose: a match here is reported as the reason, so a loose pattern
#: would make the tool answer with a warning that never failed anything.
REASON = re.compile(
    r"^(?:(?:Error|error|ERROR|FAILED|Fatal|fatal|AssertionError)\b|Traceback \(most recent call last\))"
)
#: A line that only says a case failed, used when nothing above it says why.
MARK = re.compile(r"^\u2718")


@dataclass(frozen=True)
class Detail:
    """The line that carries the reason, and the lines just before it."""

    line_number: int
    message: str
    context: tuple[str, ...]


def first_reason(lines: Iterable[str], *, context: int = 3) -> Detail | None:
    """The first line that reads as a reason, or None when the log marks a reason of its own or has none."""
    rows = [clean(raw.rstrip("\n")) for raw in lines]
    marked = [row[len(ERROR_MARKER) :].strip() for row in rows if row.startswith(ERROR_MARKER)]
    # An exit-code marker is not a reason, so it does not stop the search; a marker that says something does.
    if any(message and not Failure(0, message, ()).generic for message in marked):
        return None
    hit = next((number for number, row in enumerate(rows, start=1) if REASON.match(row.strip())), None)
    if hit is not None and rows[hit - 1].strip().startswith("Traceback"):
        # A traceback's header says that a traceback follows; the exception is the last unindented line after it.
        for number in range(hit + 1, len(rows) + 1):
            row = rows[number - 1]
            if row.startswith("##["):
                break
            if row.strip() and not row.startswith((" ", "\t")):
                hit = number
    if hit is None:
        hit = max((number for number, row in enumerate(rows, start=1) if MARK.match(row.strip())), default=None)
    if hit is None:
        return None
    before = [row.strip() for row in rows[: hit - 1] if row.strip()]
    return Detail(hit, rows[hit - 1].strip(), tuple(before[-context:] if context > 0 else ()))


def last_line_before_marker(lines: Iterable[str], *, context: int = 3) -> Detail | None:
    """The last line the log printed before it marked its exit, when no pattern names the reason.

    An audit gate says `vulnerable: ...`; nothing in that matches the patterns above, and telling the reader to look
    upwards is worse than showing them the line the step stopped after.
    """
    rows = [clean(raw.rstrip("\n")) for raw in lines]
    marker = next((number for number, row in enumerate(rows, start=1) if row.startswith(ERROR_MARKER)), None)
    if marker is None:
        return None
    for number in range(marker - 1, 0, -1):
        row = rows[number - 1].strip()
        if row.startswith("##[group]") or row.startswith("##[endgroup]"):
            # The step's own output starts after its group opened; a line above that boundary is another step's.
            return None
        if row and not row.startswith("##["):
            start = 0
            for index in range(number - 2, -1, -1):
                if rows[index].startswith("##["):
                    start = index + 1
                    break
            before = [
                line.strip() for line in rows[start : number - 1] if line.strip() and not line.startswith("##[")
            ]
            return Detail(number, row, tuple(before[-context:] if context > 0 else ()))
    return None
