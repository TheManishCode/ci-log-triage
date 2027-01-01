"""A hundred red tests that differ only in a number are one problem."""

from cilog.signatures import counts, signature


def test_numbers_are_replaced_so_two_instances_read_as_one():
    a = signature("assert 200 == 400 at tests/test_cli.py:257")
    b = signature("assert 500 == 400 at tests/test_cli.py:258")
    assert a == b
    assert "<n>" in a


def test_a_temporary_path_is_replaced():
    assert signature("cannot read /tmp/pytest-of-sandbox/pytest-564/test_a0/metrics.csv") == "cannot read <path>"


def test_the_words_of_the_message_are_kept():
    assert signature("ModuleNotFoundError: No module named 'tsdb'") == ("ModuleNotFoundError: No module named 'tsdb'")


def test_counts_puts_the_signature_that_repeats_most_first():
    got = counts(["boom 1", "boom 2", "other", "boom 3"])
    assert got == [("boom <n>", 3), ("other", 1)]
