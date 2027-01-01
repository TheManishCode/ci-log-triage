"""A real log often says what went wrong without marking it, and then marks only the exit code."""

from cilog.detail import first_reason, last_line_before_marker

REAL = [
    "2026-12-31T02:56:03.8180663Z ##[group]Run npx playwright test",
    "2026-12-31T02:56:04.0000000Z   \u2718   2 [desktop] \u203a e2e/a11y.spec.ts:19:1 \u203a signed-in screens",
    "2026-12-31T02:56:04.1000000Z     Error: /runs/new step 1",
    "2026-12-31T02:56:04.2000000Z     document-title (serious): html",
    "2026-12-31T02:56:05.2000000Z ##[error]Process completed with exit code 2.",
    "2026-12-31T02:56:06.0000000Z Error Context: test-results/error-context.md",
]


def test_the_reason_is_found_when_only_the_exit_code_is_marked():
    reason = first_reason(REAL)
    assert reason is not None
    assert reason.message == "Error: /runs/new step 1"
    assert reason.context[-1] == "\u2718   2 [desktop] \u203a e2e/a11y.spec.ts:19:1 \u203a signed-in screens"


def test_the_first_reason_is_reported_rather_than_the_last():
    """The last line a failing run prints is usually a consequence or a note; the first is the cause."""
    assert first_reason(REAL).message == "Error: /runs/new step 1"


def test_a_marked_failure_wins_over_a_lookalike_line():
    marked = [
        "2026-12-31T02:56:04.0000000Z Error: something in a warning",
        "2026-12-31T02:56:05.0000000Z ##[error]the real reason",
    ]
    assert first_reason(marked) is None


def test_a_log_with_no_failure_line_returns_nothing():
    assert first_reason(["2026-12-31T02:56:05.2000000Z ##[error]Process completed with exit code 1."]) is None


TRACEBACK = [
    "2026-12-31T02:56:03.0000000Z ##[group]Run python -m pytest",
    "2026-12-31T02:56:04.0000000Z Traceback (most recent call last):",
    '2026-12-31T02:56:04.1000000Z   File "run.py", line 12, in <module>',
    "2026-12-31T02:56:04.2000000Z     main()",
    "2026-12-31T02:56:04.3000000Z ValueError: bad input at line 3",
    "2026-12-31T02:56:05.0000000Z ##[error]Process completed with exit code 1.",
]


def test_a_python_traceback_is_reported_by_the_exception_it_ends_with():
    """The header of a traceback says a traceback follows; the last line says what went wrong, and it is the one a
    reader wants."""
    reason = first_reason(TRACEBACK)
    assert reason is not None
    assert reason.message == "ValueError: bad input at line 3"
    assert reason.line_number == 5


AUDIT = [
    "2026-12-31T02:56:03.0000000Z Found 1 known vulnerability in 1 package",
    "2026-12-31T02:56:04.0000000Z vulnerable: npm:ws@8.23.2: GHSA-25qv-j4h4-x525 (severity 7.5)",
    "2026-12-31T02:56:05.0000000Z ##[error]Process completed with exit code 1.",
]


def test_the_last_line_before_the_exit_is_offered_when_nothing_else_matches():
    """An audit gate names its finding in its own words. When no pattern matches, the line just before the exit is
    still better than telling the reader to look upwards."""
    detail = last_line_before_marker(AUDIT)
    assert detail is not None
    assert detail.message == "vulnerable: npm:ws@8.23.2: GHSA-25qv-j4h4-x525 (severity 7.5)"
    assert detail.line_number == 2


def test_the_last_line_carries_the_lines_above_it():
    """The line before the exit is a summary; the lines above it are what it summarises."""
    detail = last_line_before_marker(AUDIT, context=1)
    assert detail is not None
    assert detail.context == ("Found 1 known vulnerability in 1 package",)


def test_there_is_no_last_line_when_the_log_has_no_marker():
    assert last_line_before_marker(["2026-12-31T02:56:04.0000000Z all good"]) is None


def test_the_last_line_before_an_exit_is_not_taken_from_the_step_above():
    """A step that opens and fails at once printed nothing of its own, and reaching back into the step that finished
    before it answers with a different step's output."""
    log = [
        "##[group]Run ruff\n",
        "vulnerable: something in the lint step\n",
        "##[endgroup]\n",
        "##[group]Run pytest\n",
        "##[error]Process completed with exit code 1.\n",
        "##[endgroup]\n",
    ]
    assert last_line_before_marker(log) is None
