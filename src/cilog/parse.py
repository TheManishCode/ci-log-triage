"""Turning a raw CI log line into the text a reader wants.

GitHub writes one line per event with an ISO timestamp in front of it, and the step output carries ANSI colour the
reader never sees. Both are noise in a report, and the `##[...]` markers are not: they are how a failure is spelled.
"""

from __future__ import annotations

import re

_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z ?")
_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def clean(line: str) -> str:
    """The line without its timestamp, its ANSI colour and the carriage return a Windows log leaves at the end."""
    return _ANSI.sub("", _TIMESTAMP.sub("", line, count=1)).rstrip("\r")
