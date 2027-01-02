"""Rendering the triage as Markdown, for the place the failure is discussed.

A pull request comment is where a failure gets argued about, and a terminal report pasted there loses its shape: the
step names stop being headings and the context lines lose their indentation. The same facts, written as Markdown.
"""

from __future__ import annotations

import re

from cilog.detail import Detail
from cilog.parse import shorten
from cilog.triage import Failure

_BACKTICKS = re.compile(r"`+")


def _fence(lines: list[str]) -> str:
    """A fence longer than any run of backticks in the block, so a log that prints Markdown cannot close it early."""
    longest = max((len(run) for line in lines for run in _BACKTICKS.findall(line)), default=0)
    return "`" * max(3, longest + 1)


def markdown(
    found: list[Failure],
    repeat: list[tuple[str, int]],
    steps: list[tuple[str, int]],
    reason: Detail | None,
    tested: object | None,
    last_line: Detail | None,
    max_failures: int = 3,
    truncated: bool = False,
    step: str = "",
    line_length: int = 400,
) -> str:
    """The report as a Markdown document."""
    marked = [failure for failure in found if not failure.generic]
    lines = ["## CI triage", ""]
    if not found and reason is None and tested is None:
        lines.append("No failures in the log.")
        if truncated:
            lines.extend(["", "_This log carries no exit marker, so it may be truncated._"])
        return "\n".join(lines)
    where = f" in step **{step}**" if step else " in the log"
    if found:
        lines.append(f"{len(found)} failure(s){where}, {len(marked)} carrying a message.")
    else:
        # The same line as the terminal report: a zero count above a reason reads as nothing failed.
        lines.append("No failure carries a marker here, so the reason below is the one to read.")
    if steps:
        lines.append("")
        lines.append("Steps: " + ", ".join(f"**{name}** ({count})" for name, count in steps))
    if marked:
        first = marked[0]
        lines.append("")
        lines.append(f"**First failure** (line {first.line_number}): {shorten(first.message, line_length)}")
        if first.context:
            context = [shorten(line, line_length) for line in first.context]
            fence = _fence(context)
            lines.extend(["", fence, *context, fence])
    elif reason is not None:
        lines.append("")
        lines.append(
            f"**First reason** (line {reason.line_number}, not marked): {shorten(reason.message, line_length)}"
        )
        if reason.context:
            context = [shorten(line, line_length) for line in reason.context]
            fence = _fence(context)
            lines.extend(["", fence, *context, fence])
    elif last_line is not None:
        lines.append("")
        lines.append(
            f"**Last line before the exit** (line {last_line.line_number}): {shorten(last_line.message, line_length)}"
        )
        if last_line.context:
            context = [shorten(line, line_length) for line in last_line.context]
            fence = _fence(context)
            lines.extend(["", fence, *context, fence])
    rest = marked[1:max_failures]
    if rest:
        lines.append("")
        lines.append("Also:")
        lines.extend(f"- line {failure.line_number}: {shorten(failure.message, line_length)}" for failure in rest)
    if truncated:
        lines.append("")
        lines.append("_This log carries no exit marker, so it may be truncated and the answer may be incomplete._")
    if repeat:
        lines.append("")
        lines.append("Repeated:")
        lines.extend(f"- {count} x `{shorten(name, line_length)}`" for name, count in repeat)
    return "\n".join(lines)
