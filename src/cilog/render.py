"""Rendering the triage as Markdown, for the place the failure is discussed.

A pull request comment is where a failure gets argued about, and a terminal report pasted there loses its shape: the
step names stop being headings and the context lines lose their indentation. The same facts, written as Markdown.
"""

from __future__ import annotations

from cilog.detail import Detail
from cilog.triage import Failure


def markdown(
    found: list[Failure],
    repeat: list[tuple[str, int]],
    steps: list[tuple[str, int]],
    reason: Detail | None,
    tested: object | None,
    last_line: Detail | None,
) -> str:
    """The report as a Markdown document."""
    marked = [failure for failure in found if not failure.generic]
    lines = ["## CI triage", ""]
    if not found and reason is None and tested is None:
        lines.append("No failures in the log.")
        return "\n".join(lines)
    lines.append(f"{len(found)} failure(s) in the log, {len(marked)} carrying a message.")
    if steps:
        lines.append("")
        lines.append("Steps: " + ", ".join(f"**{name}** ({count})" for name, count in steps))
    if marked:
        first = marked[0]
        lines.append("")
        lines.append(f"**First failure** (line {first.line_number}): {first.message}")
        if first.context:
            lines.extend(["", "```", *first.context, "```"])
    elif reason is not None:
        lines.append("")
        lines.append(f"**First reason** (line {reason.line_number}, not marked): {reason.message}")
        if reason.context:
            lines.extend(["", "```", *reason.context, "```"])
    elif last_line is not None:
        lines.append("")
        lines.append(f"**Last line before the exit** (line {last_line.line_number}): {last_line.message}")
        if last_line.context:
            lines.extend(["", "```", *last_line.context, "```"])
    if repeat:
        lines.append("")
        lines.append("Repeated:")
        lines.extend(f"- {count} x `{name}`" for name, count in repeat)
    return "\n".join(lines)
