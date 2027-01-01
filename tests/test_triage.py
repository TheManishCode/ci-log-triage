"""What failed, and the lines that line needs to be read."""

from cilog.triage import failures

LOG = [
    "2026-12-31T02:56:03.8180663Z ##[group]Run pytest",
    "2026-12-31T02:56:04.0000000Z collecting ...",
    "2026-12-31T02:56:05.0000000Z tests/test_cli.py:257: AssertionError",
    "2026-12-31T02:56:05.1000000Z E   assert 200 == 400",
    "2026-12-31T02:56:05.2000000Z ##[error]Process completed with exit code 1.",
    "2026-12-31T02:56:06.0000000Z ",
    "2026-12-31T02:56:07.0000000Z ##[error]The a11y check failed on /runs/new",
]


def test_each_error_marker_becomes_one_failure():
    found = failures(LOG)
    assert [f.message for f in found] == [
        "Process completed with exit code 1.",
        "The a11y check failed on /runs/new",
    ]


def test_a_failure_carries_the_lines_before_it():
    found = failures(LOG, context=2)
    assert found[0].context == ("tests/test_cli.py:257: AssertionError", "E   assert 200 == 400")


def test_the_context_is_taken_from_the_lines_closest_to_the_error():
    found = failures(LOG, context=1)
    assert found[0].context == ("E   assert 200 == 400",)


def test_the_exit_code_marker_is_marked_as_carrying_no_detail():
    found = failures(LOG)
    assert found[0].generic is True
    assert found[1].generic is False


def test_a_log_with_no_error_marker_has_no_failures():
    assert failures(["2026-12-31T02:56:03.8180663Z all good"]) == []
