"""What failed, and the lines that line needs to be read."""

from cilog.triage import failures, step_lines, step_names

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


def test_a_failure_says_which_step_it_came_from():
    """A job log holds every step of the job; without the step, a reader has to search upwards for where they are."""
    log = [
        "2026-12-31T02:56:00.0000000Z ##[group]Run ruff check .",
        "2026-12-31T02:56:01.0000000Z Found 1 error.",
        "2026-12-31T02:56:02.0000000Z ##[endgroup]",
        "2026-12-31T02:56:03.0000000Z ##[group]Run pytest",
        "2026-12-31T02:56:04.0000000Z tests/test_cli.py:257: AssertionError",
        "2026-12-31T02:56:05.0000000Z ##[error]Process completed with exit code 1.",
    ]
    (failure,) = failures(log)
    assert failure.step == "Run pytest"


def test_a_failure_after_a_step_ends_is_not_attributed_to_that_step():
    """GitHub closes a step with `##[endgroup]`. A failure after that came from the job, not from the step that just
    finished, and naming the wrong step sends the reader to the wrong place."""
    log = [
        "2026-12-31T02:56:03.0000000Z ##[group]Run pytest",
        "2026-12-31T02:56:04.0000000Z 40 passed",
        "2026-12-31T02:56:05.0000000Z ##[endgroup]",
        "2026-12-31T02:56:06.0000000Z ##[error]the upload failed",
    ]
    (failure,) = failures(log)
    assert failure.step == ""


def test_a_context_line_is_not_another_marker():
    """Markers are the log's own bookkeeping, not the output that explains a failure, and printing them as context wastes
    the three lines the reader asked for."""
    log = [
        "2026-12-31T02:56:00.0000000Z the build started",
        "2026-12-31T02:56:01.0000000Z ##[command]/usr/bin/tar xz --overwrite -f /tmp/abc",
        "2026-12-31T02:56:02.0000000Z ##[error]Process completed with exit code 1.",
    ]
    (failure,) = failures(log)
    assert failure.context == ("the build started",)


def test_step_lines_keeps_both_runs_of_a_step_that_opens_twice():
    """A job can run the same step twice, and the reader asking about that step wants both runs, not the last one."""
    log = [
        "##[group]Run pytest\n",
        "Error: first run failed\n",
        "##[endgroup]\n",
        "##[group]Run ruff\n",
        "all files formatted\n",
        "##[endgroup]\n",
        "##[group]Run pytest\n",
        "Error: second run failed\n",
        "##[endgroup]\n",
    ]
    assert [line.strip() for line in step_lines(log, "Run pytest")] == [
        "Error: first run failed",
        "Error: second run failed",
    ]


def test_step_lines_stops_at_the_end_of_the_step():
    """A line after the group closed belongs to the job, not to the step, and attributing it would blame the wrong one."""
    log = ["##[group]Run pytest\n", "Error: in the step\n", "##[endgroup]\n", "Error: after the step\n"]
    assert [line.strip() for line in step_lines(log, "Run pytest")] == ["Error: in the step"]


def test_step_names_lists_each_step_once_in_order():
    log = ["##[group]Run pytest\n", "##[endgroup]\n", "##[group]Run ruff\n", "##[endgroup]\n", "##[group]Run pytest\n"]
    assert step_names(log) == ["Run pytest", "Run ruff"]


def test_the_context_of_a_failure_does_not_reach_into_the_step_above():
    """The lines a failure is read against are its own step's, and a line from the step that finished before it
    belongs to a different conversation."""
    log = [
        "##[group]Run ruff\n",
        "src/app.py:1:1: E501 Line too long\n",
        "##[endgroup]\n",
        "##[group]Run pytest\n",
        "tests/test_app.py:3: AssertionError\n",
        "##[error]the test failed\n",
        "##[endgroup]\n",
    ]
    found = failures(log, context=3)
    assert found[0].context == ("tests/test_app.py:3: AssertionError",)
