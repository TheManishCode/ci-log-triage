"""A CI log line carries a timestamp the reader does not care about and colours the reader cannot see."""

from cilog.parse import clean


def test_the_timestamp_github_puts_in_front_of_every_line_is_dropped():
    assert clean("2026-12-31T02:56:03.8180663Z Starting the job") == "Starting the job"


def test_a_line_without_a_timestamp_is_left_alone():
    assert clean("Starting the job") == "Starting the job"


def test_ansi_colour_is_removed():
    assert clean("2026-12-31T02:56:03.8180663Z \x1b[36;1mnote\x1b[0m") == "note"


def test_the_marker_a_failure_carries_survives_cleaning():
    assert clean("2026-12-31T02:56:03.8180663Z ##[error]Process completed with exit code 1.") == (
        "##[error]Process completed with exit code 1."
    )


def test_a_carriage_return_from_a_windows_log_is_dropped():
    """A log written on Windows ends its lines with CRLF, and a message that keeps the CR prints over itself."""
    assert (
        clean("2026-12-31T02:56:03.8180663Z ##[error]the build failed\r\n".rstrip("\n")) == "##[error]the build failed"
    )
