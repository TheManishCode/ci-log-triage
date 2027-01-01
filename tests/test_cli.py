"""The command reads a log and prints what failed."""

import json

from cilog.__main__ import main

LOG = """2026-12-31T02:56:03.8180663Z ##[group]Run pytest
2026-12-31T02:56:04.0000000Z tests/test_cli.py:257: AssertionError
2026-12-31T02:56:05.0000000Z E   assert 200 == 400
2026-12-31T02:56:05.2000000Z ##[error]Process completed with exit code 1.
2026-12-31T02:56:06.0000000Z ##[error]cannot read /tmp/pytest-of-sandbox/pytest-564/metrics.csv
2026-12-31T02:56:07.0000000Z ##[error]cannot read /tmp/pytest-of-sandbox/pytest-565/metrics.csv
"""


def _write(tmp_path, text=LOG):
    path = tmp_path / "job.log"
    path.write_text(text, encoding="utf-8")
    return path


def test_the_report_names_the_first_failure_that_carries_detail(tmp_path, capsys):
    assert main([str(_write(tmp_path))]) == 0
    out = capsys.readouterr().out
    assert "cannot read <path>" in out.replace("/tmp/pytest-of-sandbox/pytest-564/metrics.csv", "<path>")
    assert "E   assert 200 == 400" in out


def test_the_report_counts_the_failures_that_repeat(tmp_path, capsys):
    assert main([str(_write(tmp_path))]) == 0
    out = capsys.readouterr().out
    assert "2 x cannot read <path>" in out


def test_a_log_that_only_carries_exit_code_markers_says_so(tmp_path, capsys):
    path = _write(tmp_path, "2026-12-31T02:56:05.2000000Z ##[error]Process completed with exit code 1.\n")
    assert main([str(path)]) == 0
    assert "no failure carries a message" in capsys.readouterr().out


def test_json_output_is_one_document(tmp_path, capsys):
    assert main([str(_write(tmp_path)), "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["failures"][0]["message"].startswith("Process completed with exit code")
    assert document["signatures"][0] == ["cannot read <path>", 2]


def test_a_log_that_cannot_be_read_is_an_input_error(tmp_path, capsys):
    assert main([str(tmp_path / "missing.log")]) == 2
    assert "cannot read" in capsys.readouterr().err
