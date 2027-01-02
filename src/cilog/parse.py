"""Turning a raw CI log line into the text a reader wants.

GitHub writes one line per event with an ISO timestamp in front of it, and the step output carries ANSI colour the
reader never sees. Both are noise in a report, and the `##[...]` markers are not: they are how a failure is spelled.
"""

from __future__ import annotations

import re

_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z ?")
#: `gh run view --log-failed` puts the job and step in tab-separated columns before the timestamp, which then is not at
#: the start of the line. Without this the marker is never found and a failed job reads as no failures.
_GH_COLUMNS = re.compile(r"^(?:[^\t]*\t){1,2}(?=\d{4}-\d{2}-\d{2}T)")
_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def clean(line: str) -> str:
    """The line without its timestamp, its ANSI colour and the carriage return a Windows log leaves at the end."""
    return _ANSI.sub("", _TIMESTAMP.sub("", _GH_COLUMNS.sub("", line), count=1)).rstrip("\r")


def shorten(line: str, limit: int = 400) -> str:
    """A log line cut to something a report can hold, with the number of characters left out named."""
    if limit <= 0 or len(line) <= limit:
        return line
    return f"{line[:limit]} ... [{len(line) - limit} more characters]"
