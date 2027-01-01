"""The runner's own summary, which is the whole record when a log stops before the marker."""

from cilog.summary import summary


def test_a_failed_test_is_named():
    got = summary(["2026-12-31T02:56:04.1000000Z FAILED tests/test_a.py::test_one - AssertionError: 1 != 2"])
    assert got is not None
    assert got.failed == ("tests/test_a.py::test_one",)


def test_a_collection_error_is_named_too():
    """pytest reports a collection error as `ERROR`, and a run that fails at collection has no failed tests at all."""
    got = summary(
        [
            "2026-12-31T02:56:04.1000000Z ERROR tests/test_c.py - fixture 'db' not found",
            "2026-12-31T02:56:04.3000000Z 1 error in 0.40s",
        ]
    )
    assert got is not None
    assert got.failed == ("tests/test_c.py",)
    assert got.totals == "1 error in 0.40s"
