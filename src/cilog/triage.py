"""Finding the failures in a log, and the lines each one needs to be read.

GitHub marks a failed step with `##[error]`, and then marks the step's exit with one more: the second says nothing a
reader did not already know from the first, so it is kept but marked as carrying no detail.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from cilog.parse import clean

ERROR_MARKER = "##[error]"
GROUP_MARKER = "##[group]"
GROUP_END = "##[endgroup]"
_GENERIC = re.compile(r"^Process completed with exit code \d+\.$")


@dataclass(frozen=True)
class Failure:
    """One marked failure, with the lines just before it."""

    line_number: int
    message: str
    context: tuple[str, ...]
    step: str = ""

    @property
    def generic(self) -> bool:
        """True when the message only reports the exit code, which the reader already knows."""
        return _GENERIC.match(self.message) is not None


def failures(lines: Iterable[str], *, context: int = 3) -> list[Failure]:
    """Every failure in the log, in the order the log gave them."""
    found: list[Failure] = []
    recent: list[str] = []
    step = ""
    for number, raw in enumerate(lines, start=1):
        text = clean(raw.rstrip("\n"))
        if text.startswith(GROUP_MARKER):
            # Every step of the job opens a group, so the open group is the step the failure came from. The lines the
            # step above printed are a different conversation, so they are not context for a failure below them.
            step = text[len(GROUP_MARKER) :].strip()
            recent = []
            continue
        if text.startswith(GROUP_END):
            # A failure after the step closed came from the job, not from the step that just finished.
            step = ""
            recent = []
            continue
        if text.startswith(ERROR_MARKER):
            message = text[len(ERROR_MARKER) :].strip()
            found.append(Failure(number, message, tuple(recent[-context:] if context > 0 else ()), step))
            continue
        if text.strip() and not text.startswith("##["):
            # A marker is the log's own bookkeeping, not the output that explains a failure.
            recent.append(text)
    return found


def step_lines(lines: Iterable[str], name: str) -> list[str]:
    """The lines one step printed, so a reader asking about that step is not handed another step's reason."""
    kept: list[str] = []
    inside = False
    for raw in lines:
        text = clean(raw.rstrip("\n"))
        if text.startswith(GROUP_MARKER):
            # A step that opens again with the same name is the same conversation to the reader, so both runs are kept.
            inside = text[len(GROUP_MARKER) :].strip() == name
            continue
        if text.startswith(GROUP_END):
            inside = False
            continue
        if inside:
            kept.append(raw)
    return kept


def step_names(lines: Iterable[str]) -> list[str]:
    """Every step the log opens, in order, so a caller can be told which names exist."""
    names: list[str] = []
    for raw in lines:
        text = clean(raw.rstrip("\n"))
        if text.startswith(GROUP_MARKER):
            name = text[len(GROUP_MARKER) :].strip()
            if name and name not in names:
                names.append(name)
    return names
