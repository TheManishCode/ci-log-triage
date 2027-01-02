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


UNMARKED = """2026-12-31T02:56:04.0000000Z   \u2718   2 [desktop] \u203a e2e/a11y.spec.ts:19:1 \u203a signed-in screens
2026-12-31T02:56:04.1000000Z     Error: /runs/new step 1
2026-12-31T02:56:05.2000000Z ##[error]Process completed with exit code 2.
"""


def test_the_report_names_the_reason_a_log_did_not_mark(tmp_path, capsys):
    assert main([str(_write(tmp_path, UNMARKED))]) == 0
    out = capsys.readouterr().out
    assert "Error: /runs/new step 1" in out
    assert "e2e/a11y.spec.ts:19:1" in out


def test_json_output_carries_the_unmarked_reason_too(tmp_path, capsys):
    assert main([str(_write(tmp_path, UNMARKED)), "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["detail"]["message"] == "Error: /runs/new step 1"


def test_the_report_says_which_step_failed(tmp_path, capsys):
    log = (
        "2026-12-31T02:56:03.0000000Z ##[group]Run pytest\n"
        "2026-12-31T02:56:04.0000000Z tests/test_cli.py:257: AssertionError\n"
        "2026-12-31T02:56:05.0000000Z ##[error]the a11y check failed\n"
    )
    assert main([str(_write(tmp_path, log))]) == 0
    assert "in step 'Run pytest'" in capsys.readouterr().out


def test_a_log_can_arrive_on_stdin(monkeypatch, capsys):
    """A job log is usually piped in from the command that fetched it, and writing it to a file first is a step nobody
    wants."""
    import io
    import sys

    monkeypatch.setattr(sys, "stdin", io.StringIO("2026-12-31T02:56:05.0000000Z ##[error]the real reason\n"))
    assert main(["-"]) == 0
    assert "the real reason" in capsys.readouterr().out


MANY = """2026-12-31T02:56:04.0000000Z ##[group]Run pytest
2026-12-31T02:56:04.1000000Z ##[error]tests/test_a.py: three assertions failed
2026-12-31T02:56:04.2000000Z ##[error]tests/test_b.py: the fixture expired
2026-12-31T02:56:04.3000000Z ##[error]tests/test_c.py: no such table
2026-12-31T02:56:05.0000000Z ##[error]Process completed with exit code 1.
"""


def test_the_report_names_the_other_failures_too(tmp_path, capsys):
    """A job usually fails more than once. The report named the first and left the rest to the reader."""
    assert main([str(_write(tmp_path, MANY))]) == 0
    out = capsys.readouterr().out
    assert "also:" in out
    assert "tests/test_b.py: the fixture expired" in out
    assert "tests/test_c.py: no such table" in out


def test_max_bounds_how_many_failures_are_listed(tmp_path, capsys):
    assert main([str(_write(tmp_path, MANY)), "--max", "1"]) == 0
    out = capsys.readouterr().out
    assert "also:" not in out


PYTEST_SUMMARY = """2026-12-31T02:56:04.0000000Z ##[group]Run pytest
2026-12-31T02:56:04.1000000Z FAILED tests/test_a.py::test_one - AssertionError: assert 1 == 2
2026-12-31T02:56:04.2000000Z FAILED tests/test_b.py::test_two - KeyError: 'x'
2026-12-31T02:56:04.3000000Z 2 failed, 40 passed in 3.12s
"""


def test_a_log_that_stops_before_the_marker_still_names_the_failed_tests(tmp_path, capsys):
    """A log can end at the test summary, before GitHub writes its marker, and the summary is the answer."""
    assert main([str(_write(tmp_path, PYTEST_SUMMARY))]) == 0
    out = capsys.readouterr().out
    assert "2 failed" in out
    assert "tests/test_a.py::test_one" in out


def test_json_output_carries_the_runner_summary(tmp_path, capsys):
    assert main([str(_write(tmp_path, PYTEST_SUMMARY)), "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["runner_summary"] == {
        "failed": ["tests/test_a.py::test_one", "tests/test_b.py::test_two"],
        "totals": "2 failed, 40 passed in 3.12s",
    }


def test_a_caller_can_ask_for_a_failing_exit_status(tmp_path, capsys):
    """The default is to answer a question, but a script that re-runs a job wants a status it can branch on."""
    assert main([str(_write(tmp_path, MANY)), "--fail-on-error"]) == 1
    capsys.readouterr()
    clean_log = "2026-12-31T02:56:04.0000000Z all good\n"
    assert main([str(_write(tmp_path, clean_log)), "--fail-on-error"]) == 0


AUDIT = """2026-12-31T02:56:03.0000000Z Found 1 known vulnerability in 1 package
2026-12-31T02:56:04.0000000Z vulnerable: npm:ws@8.23.2: GHSA-25qv-j4h4-x525 (severity 7.5)
2026-12-31T02:56:05.0000000Z ##[error]Process completed with exit code 1.
"""


def test_the_report_offers_the_line_before_the_exit_when_nothing_matches(tmp_path, capsys):
    assert main([str(_write(tmp_path, AUDIT))]) == 0
    out = capsys.readouterr().out
    assert "last line before the exit" in out
    assert "GHSA-25qv-j4h4-x525" in out


def test_json_output_carries_the_line_before_the_exit(tmp_path, capsys):
    assert main([str(_write(tmp_path, AUDIT)), "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["last_line"]["message"].startswith("vulnerable: npm:ws@8.23.2")


TWO_STEPS = """2026-12-31T02:56:04.0000000Z ##[group]Run lint
2026-12-31T02:56:04.0500000Z src/a.py:3:1: F401 'os' imported but unused
2026-12-31T02:56:04.1000000Z ##[error]src/a.py: unused import
2026-12-31T02:56:04.2000000Z ##[endgroup]
2026-12-31T02:56:04.3000000Z ##[group]Run pytest
2026-12-31T02:56:04.4000000Z ##[error]tests/test_a.py: one failed
2026-12-31T02:56:04.5000000Z ##[error]tests/test_b.py: two failed
2026-12-31T02:56:05.0000000Z ##[error]Process completed with exit code 1.
"""


def test_the_report_says_which_steps_the_failures_came_from(tmp_path, capsys):
    """A job with three failures in two steps is two things to fix, and the report should say so without the reader
    counting the step names themselves."""
    assert main([str(_write(tmp_path, TWO_STEPS))]) == 0
    out = capsys.readouterr().out
    assert "steps:" in out
    assert "Run pytest (2)" in out
    assert "Run lint (1)" in out


def test_json_output_counts_the_failures_per_step(tmp_path, capsys):
    assert main([str(_write(tmp_path, TWO_STEPS)), "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["steps"] == {"Run pytest": 2, "Run lint": 1}


def test_a_caller_can_ask_for_one_step_only(tmp_path, capsys):
    """A job with a lint failure and a test failure is two conversations; a caller looking at one wants the other out of
    the report."""
    assert main([str(_write(tmp_path, TWO_STEPS)), "--step", "Run lint"]) == 0
    out = capsys.readouterr().out
    assert "unused import" in out
    assert "tests/test_a.py" not in out


def test_the_command_can_say_which_version_it_is(capsys):
    """A tool that a pipeline pins has to be able to say what is installed."""
    from cilog import __version__

    try:
        main(["--version"])
    except SystemExit as exit_code:
        assert exit_code.code == 0
    assert __version__ in capsys.readouterr().out


def test_an_empty_log_is_an_input_error_not_a_clean_run(tmp_path, capsys):
    """An empty log means the fetch failed, not that the job passed; reporting no failures for it would be a false
    all-clear, which is the worst answer this tool can give."""
    assert main([str(_write(tmp_path, ""))]) == 2
    assert "empty" in capsys.readouterr().err


def test_a_clean_log_is_reported_as_clean(tmp_path, capsys):
    """A log with nothing wrong in it was answered with the sentence about exit-code markers, which describes a failure
    that happened, not a job that passed."""
    assert main([str(_write(tmp_path, "2026-12-31T02:56:04.0000000Z 40 passed in 3.12s\n"))]) == 0
    out = capsys.readouterr().out
    assert "no failures" in out
    assert "exit-code markers" not in out


def test_the_repeated_section_does_not_count_the_exit_code(tmp_path, capsys):
    """Every failing step ends with the same exit-code marker, so counting it as a repeated failure puts a line in the
    report that is always there and never tells anyone anything."""
    assert main([str(_write(tmp_path, MANY))]) == 0
    out = capsys.readouterr().out
    assert "Process completed with exit code" not in out.split("repeated:")[-1]


def test_a_markdown_report_can_be_pasted_into_a_pull_request(tmp_path, capsys):
    """The place a failure is discussed is the pull request, and pasting a terminal report there loses its shape."""
    assert main([str(_write(tmp_path, TWO_STEPS)), "--markdown"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("## CI triage")
    assert "**Run pytest** (2)" in out or "Run pytest (2)" in out
    assert "```" in out  # the context is quoted as code, so indentation survives


def test_a_compressed_log_is_read(tmp_path, capsys):
    """A log kept for later is usually kept compressed, and asking a reader to gunzip it first is a step this tool can
    take itself."""
    import gzip

    path = tmp_path / "job.log.gz"
    path.write_bytes(gzip.compress(b"2026-12-31T02:56:05.0000000Z ##[error]the real reason\n"))
    assert main([str(path)]) == 0
    assert "the real reason" in capsys.readouterr().out


def test_json_output_says_what_produced_it(tmp_path, capsys):
    """A JSON document outlives the run that wrote it; without the tool and its version in it, nobody can say which
    version's reading of a log they are looking at."""
    from cilog import __version__

    assert main([str(_write(tmp_path, MANY)), "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["tool"] == "ci-log-triage"
    assert document["version"] == __version__


def test_a_log_with_no_exit_marker_is_called_out_as_possibly_truncated(tmp_path, capsys):
    """GitHub writes its exit marker when the step ends; a log without one was cut short, and a reader should know the
    answer may be missing the end of the story."""
    assert main([str(_write(tmp_path, PYTEST_SUMMARY))]) == 0
    assert "may be truncated" in capsys.readouterr().out


def test_the_markdown_report_lists_the_other_failures_and_the_truncation(tmp_path, capsys):
    """The Markdown is the report that gets kept, so it has to carry what the terminal report carries: the other
    failures, and the warning that the log was cut short."""
    assert main([str(_write(tmp_path, MANY)), "--markdown"]) == 0
    out = capsys.readouterr().out
    assert "tests/test_b.py: the fixture expired" in out

    assert main([str(_write(tmp_path, PYTEST_SUMMARY)), "--markdown"]) == 0
    assert "may be truncated" in capsys.readouterr().out


def test_a_compressed_log_can_arrive_on_stdin(monkeypatch, capsys):
    """A log is fetched and piped in as often as it is saved, and a log fetched from GitHub is gzip: reading stdin as
    text turned the compressed bytes into mojibake instead of the log."""
    import gzip
    import io
    import sys

    compressed = gzip.compress(b"2026-12-31T02:56:05.0000000Z ##[error]the real reason\n")
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(compressed), encoding="utf-8", errors="replace"))

    assert main(["-"]) == 0
    assert "the real reason" in capsys.readouterr().out


def test_two_output_formats_at_once_is_a_usage_error(tmp_path, capsys):
    """JSON and Markdown both replace the report, so asking for both used to print JSON and drop the Markdown request
    without a word: the caller believes it has the document it asked for."""
    assert main([str(_write(tmp_path)), "--json", "--markdown"]) == 2
    captured = capsys.readouterr()
    assert "--json and --markdown" in captured.err
    assert captured.out == ""


def test_the_json_says_the_log_may_be_truncated(tmp_path, capsys):
    """The text report warns that a log without an exit marker may be truncated, and the JSON reader got no such
    warning, so a partial log read as a complete answer."""
    path = tmp_path / "job.log"
    path.write_text("2026-12-31T02:56:04.0000000Z tests/test_cli.py:257: AssertionError\n", encoding="utf-8")
    assert main([str(path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["truncated"] is True


STEPPED_LOG = """2026-12-31T02:56:03.8180663Z ##[group]Run ruff
2026-12-31T02:56:03.9000000Z Error: the lint step never found its config
2026-12-31T02:56:04.0000000Z ##[endgroup]
2026-12-31T02:56:04.5000000Z ##[group]Run pytest
2026-12-31T02:56:05.0000000Z ##[error]Process completed with exit code 1.
2026-12-31T02:56:06.0000000Z ##[endgroup]
"""


def test_a_step_filter_keeps_the_reason_inside_that_step(tmp_path, capsys):
    """The failures were filtered to one step while the unmarked reason came from the whole log, so a reader asking
    about the test step was handed the lint step's error."""
    path = tmp_path / "job.log"
    path.write_text(STEPPED_LOG, encoding="utf-8")
    assert main([str(path), "--step", "Run pytest", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["detail"] is None


def test_a_step_that_passed_is_an_answer_not_an_input_error(tmp_path, capsys):
    """A step that ran and failed nothing is a real answer to the question asked; only a step the log never names is
    the caller's mistake."""
    path = tmp_path / "job.log"
    path.write_text(QUIET_STEP_LOG, encoding="utf-8")
    assert main([str(path), "--step", "Run lint"]) == 0
    assert "carries no failure" in capsys.readouterr().out


def test_a_step_name_that_matches_nothing_names_the_steps_that_exist(tmp_path, capsys):
    """The caller typed part of a step name; being told only that it matched nothing left them to find the exact
    spelling in the log themselves."""
    path = tmp_path / "job.log"
    path.write_text(STEPPED_LOG, encoding="utf-8")
    assert main([str(path), "--step", "pytest"]) == 2
    err = capsys.readouterr().err
    assert "Run pytest" in err


def test_a_long_step_list_is_cut_short(tmp_path, capsys):
    """A real job log opens dozens of groups, so listing them all buried the error it was meant to help with."""
    path = tmp_path / "job.log"
    rows = [f"##[group]Run step {number}\n##[endgroup]" for number in range(1, 9)]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    assert main([str(path), "--step", "nope"]) == 2
    err = capsys.readouterr().err
    assert "Run step 1" in err
    assert "Run step 8" not in err
    assert "8 steps" in err


def test_max_zero_lists_no_failed_test_names(tmp_path, capsys):
    """`--signatures 0` prints no signatures, so `--max 0` reading as 1 was two spellings of "none" answering
    differently."""
    path = tmp_path / "job.log"
    path.write_text(
        "2026-12-31T02:56:04.0000000Z FAILED tests/test_a.py::test_one - AssertionError\n"
        "2026-12-31T02:56:04.1000000Z FAILED tests/test_b.py::test_two - AssertionError\n"
        "2026-12-31T02:56:04.2000000Z 2 failed, 4 passed in 1.20s\n",
        encoding="utf-8",
    )
    assert main([str(path), "--max", "0"]) == 0
    out = capsys.readouterr().out
    assert "tests/test_a.py::test_one" not in out
    assert "2 failed, 4 passed" in out


def test_a_context_line_holding_a_fence_does_not_close_the_block(tmp_path, capsys):
    """A log that prints Markdown - a test fixture, a README diff - carries a triple backtick of its own, and the
    report's own fence then ended early and garbled the rest of the comment."""
    path = tmp_path / "job.log"
    path.write_text(
        "2026-12-31T02:56:04.0000000Z ```\n2026-12-31T02:56:04.1000000Z E   assert 200 == 400\n"
        "2026-12-31T02:56:05.0000000Z ##[error]the build failed\n",
        encoding="utf-8",
    )
    assert main([str(path), "--markdown"]) == 0
    out = capsys.readouterr().out
    assert "````" in out, out
    block = out.split("````\n", 1)[1]
    assert "```\nE   assert 200 == 400" in block, out


def test_fail_on_error_does_not_fail_on_a_step_that_passed(tmp_path, capsys):
    """The flag means "exit 1 when the log carries a failure"; a named step that carries none was exiting 1 anyway,
    which would fail a script on an answer that said nothing failed."""
    path = tmp_path / "job.log"
    path.write_text(QUIET_STEP_LOG, encoding="utf-8")
    assert main([str(path), "--step", "Run lint", "--fail-on-error"]) == 0


QUIET_STEP_LOG = """2026-12-31T02:56:03.8180663Z ##[group]Run lint
2026-12-31T02:56:03.9000000Z all files already formatted
2026-12-31T02:56:04.0000000Z ##[endgroup]
2026-12-31T02:56:04.5000000Z ##[group]Run pytest
2026-12-31T02:56:05.0000000Z ##[error]the test failed
2026-12-31T02:56:06.0000000Z ##[endgroup]
"""


def test_a_step_that_passed_still_answers_json_with_json(tmp_path, capsys):
    """The step report was prose, so a caller parsing the JSON it asked for got a parse error on a step that simply
    passed."""
    path = tmp_path / "job.log"
    path.write_text(QUIET_STEP_LOG, encoding="utf-8")
    assert main([str(path), "--step", "Run lint", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["failures"] == []
    assert document["step"] == "Run lint"


def test_a_step_that_failed_without_a_marker_shows_its_reason(tmp_path, capsys):
    """A step can fail without GitHub marking a message; the answer said the step carried no failure while its own
    lines named the reason."""
    path = tmp_path / "job.log"
    path.write_text(STEPPED_LOG, encoding="utf-8")
    assert main([str(path), "--step", "Run ruff"]) == 0
    assert "the lint step never found its config" in capsys.readouterr().out


def test_a_report_with_no_marked_failure_does_not_open_with_a_zero_count(tmp_path, capsys):
    """The headline read "0 failure(s) in the log" above a reason, which a reader skims as nothing failed."""
    path = tmp_path / "job.log"
    path.write_text(STEPPED_LOG, encoding="utf-8")
    assert main([str(path), "--step", "Run ruff"]) == 0
    out = capsys.readouterr().out
    assert not out.startswith("0 failure(s)")
    assert "no failure carries a marker here" in out


def test_the_markdown_report_has_no_zero_count_either(tmp_path, capsys):
    """The Markdown report carried the same zero count, and that is the copy pasted into a pull request."""
    path = tmp_path / "job.log"
    path.write_text(STEPPED_LOG, encoding="utf-8")
    assert main([str(path), "--step", "Run ruff", "--markdown"]) == 0
    out = capsys.readouterr().out
    assert "0 failure(s)" not in out
    assert "never found its config" in out


def test_a_truncated_compressed_log_is_an_input_error_not_a_crash(tmp_path, capsys):
    """A download that stopped early leaves a gzip stream without its end marker, and decompressing it raises EOFError,
    which the reader did not catch: the tool answered with a traceback."""
    import gzip

    path = tmp_path / "job.log.gz"
    whole = gzip.compress(b"2026-12-31T02:56:05.0000000Z ##[error]the real reason\n" * 50)
    path.write_bytes(whole[: len(whole) // 2])
    assert main([str(path)]) == 2
    assert "cannot decompress" in capsys.readouterr().err


def test_a_step_report_says_the_count_is_for_that_step(tmp_path, capsys):
    """The headline said "in the log" while the failures had been filtered to one step, so a reader took a step's
    count for the job's."""
    path = tmp_path / "job.log"
    path.write_text(STEPPED_LOG, encoding="utf-8")
    assert main([str(path), "--step", "Run pytest"]) == 0
    out = capsys.readouterr().out
    assert "in step 'Run pytest'" in out
    assert "in the log" not in out


def test_a_log_from_gh_run_view_is_read_like_any_other(tmp_path, capsys):
    """`gh run view --log-failed` puts the job and step in front of the timestamp in tab-separated columns, so the
    timestamp is not at the start of the line: the marker was then never found and a failed job read as no failures."""
    path = tmp_path / "job.log"
    path.write_text(
        "build\tRun pytest\t2026-12-31T02:56:05.0000000Z ##[error]the real reason\n",
        encoding="utf-8",
    )
    assert main([str(path)]) == 0
    out = capsys.readouterr().out
    assert "the real reason" in out
    assert "no failures in the log" not in out


def test_every_json_answer_has_the_same_keys(tmp_path, capsys):
    """A caller writes one parser; a document that gains or loses a key depending on which path answered breaks it
    silently, and the passed-step path used to answer prose instead of JSON at all."""
    path = tmp_path / "job.log"
    path.write_text(STEPPED_LOG, encoding="utf-8")
    assert main([str(path), "--json"]) == 0
    full = set(json.loads(capsys.readouterr().out))
    assert main([str(path), "--step", "Run pytest", "--json"]) == 0
    narrowed = set(json.loads(capsys.readouterr().out))
    path.write_text(QUIET_STEP_LOG, encoding="utf-8")
    assert main([str(path), "--step", "Run lint", "--json"]) == 0
    empty = set(json.loads(capsys.readouterr().out))
    assert full == narrowed == empty


def test_a_log_with_no_marker_at_all_warns_it_may_be_truncated(tmp_path, capsys):
    """A log that stops before the job finished carries no marker and no reason, and the report said "no failures in
    the log" with no warning: a fetch that stopped early read as a passing job."""
    path = tmp_path / "job.log"
    path.write_text("2026-12-31T02:56:04.0000000Z collecting tests\n", encoding="utf-8")
    assert main([str(path)]) == 0
    out = capsys.readouterr().out
    assert "may be truncated" in out


def test_an_empty_step_name_is_a_usage_error(tmp_path, capsys):
    """A caller building the argument from a variable can pass an empty string, and the report then answered as though a
    step had been named while showing the job-level failures."""
    path = tmp_path / "job.log"
    path.write_text(STEPPED_LOG, encoding="utf-8")
    assert main([str(path), "--step", ""]) == 2
    assert "--step needs a step name" in capsys.readouterr().err


def test_a_job_log_saved_as_a_zip_is_read(tmp_path, capsys):
    """GitHub serves a job's log as a zip, so the file a caller saves from the API is a zip; only a gzip was read, and
    a zip was answered as a log of no failures."""
    import zipfile

    path = tmp_path / "logs.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("job.log", "2026-12-31T02:56:05.0000000Z ##[error]the real reason\n")
    assert main([str(path)]) == 0
    assert "the real reason" in capsys.readouterr().out


def test_a_zip_of_several_logs_needs_the_one_to_read_named(tmp_path, capsys):
    """A run's logs zip holds one log per job, and reading the first would answer about a job the caller did not ask
    about."""
    import zipfile

    path = tmp_path / "logs.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("lint.log", "2026-12-31T02:56:05.0000000Z ##[error]the lint step failed\n")
        archive.writestr("test.log", "2026-12-31T02:56:05.0000000Z ##[error]the test step failed\n")

    assert main([str(path)]) == 2
    assert "lint.log" in capsys.readouterr().err

    assert main([str(path), "--member", "test.log"]) == 0
    out = capsys.readouterr().out
    assert "the test step failed" in out
    assert "the lint step failed" not in out


def test_a_very_long_line_does_not_flood_the_report(tmp_path, capsys):
    """A minified bundle or a one-line JSON dump lands in a log as a single enormous line, and printing it whole made
    the report unreadable and a pull-request comment unusable."""
    long_line = "E   assert " + "x" * 4000
    path = tmp_path / "job.log"
    path.write_text(
        f"2026-12-31T02:56:04.0000000Z {long_line}\n2026-12-31T02:56:05.0000000Z ##[error]the build failed\n",
        encoding="utf-8",
    )
    assert main([str(path)]) == 0
    out = capsys.readouterr().out
    assert max(len(line) for line in out.splitlines()) < 500
    assert "more characters" in out


def test_the_json_keeps_the_whole_line_the_report_cuts(tmp_path, capsys):
    """Cutting a line is a display choice; a machine reading the document wants the text the log held, so the two
    answers differ on purpose."""
    long_line = "E   assert " + "x" * 4000
    path = tmp_path / "job.log"
    path.write_text(
        f"2026-12-31T02:56:04.0000000Z {long_line}\n2026-12-31T02:56:05.0000000Z ##[error]the build failed\n",
        encoding="utf-8",
    )
    assert main([str(path), "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["failures"][0]["context"] == [long_line]


def test_a_repeated_long_message_is_cut_too(tmp_path, capsys):
    """The signature list printed the message whole, so one repeated enormous line flooded the report even after the
    first failure had been cut."""
    long_line = "##[error]" + "y" * 4000
    path = tmp_path / "job.log"
    path.write_text(
        f"2026-12-31T02:56:04.0000000Z {long_line}\n2026-12-31T02:56:05.0000000Z {long_line}\n", encoding="utf-8"
    )
    assert main([str(path)]) == 0
    out = capsys.readouterr().out
    assert "repeated:" in out
    assert max(len(line) for line in out.splitlines()) < 500


def test_the_line_length_is_the_callers_choice(tmp_path, capsys):
    """400 characters is a default, not a rule: a caller reading a log where the interesting part is past 400 needs to
    widen it, and one pasting into a narrow comment needs to narrow it."""
    long_line = "E   assert " + "z" * 200
    path = tmp_path / "job.log"
    path.write_text(
        f"2026-12-31T02:56:04.0000000Z {long_line}\n2026-12-31T02:56:05.0000000Z ##[error]the build failed\n",
        encoding="utf-8",
    )
    assert main([str(path), "--line-length", "0"]) == 0
    assert long_line in capsys.readouterr().out

    assert main([str(path), "--line-length", "40"]) == 0
    assert max(len(line) for line in capsys.readouterr().out.splitlines()) < 90


def test_all_reports_every_log_in_a_zip(tmp_path, capsys):
    """A run's zip holds one log per job, and asking "what failed" about the run is the first question anyone asks."""
    import zipfile

    path = tmp_path / "logs.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("lint.log", "2026-12-31T02:56:05.0000000Z ##[error]the lint step failed\n")
        archive.writestr("test.log", "2026-12-31T02:56:05.0000000Z all good\n")
    assert main([str(path), "--all"]) == 0
    out = capsys.readouterr().out
    assert "lint.log: 1 failure(s), 1 carrying a message" in out
    assert "test.log: no failures" in out

    assert main([str(path), "--all", "--markdown"]) == 2
    assert "--all" in capsys.readouterr().err


def test_fail_on_error_covers_the_whole_run(tmp_path, capsys):
    """A script branching on "did this run fail" needs the status of the run, not of whichever job was printed last."""
    import zipfile

    failing = tmp_path / "failing.zip"
    with zipfile.ZipFile(failing, "w") as archive:
        archive.writestr("lint.log", "2026-12-31T02:56:05.0000000Z ##[error]the lint step failed\n")
        archive.writestr("test.log", "2026-12-31T02:56:05.0000000Z all good\n")
    assert main([str(failing), "--all", "--fail-on-error"]) == 1

    clean = tmp_path / "clean.zip"
    with zipfile.ZipFile(clean, "w") as archive:
        archive.writestr("lint.log", "2026-12-31T02:56:05.0000000Z all good\n")
        archive.writestr("test.log", "2026-12-31T02:56:05.0000000Z all good\n")
    assert main([str(clean), "--all", "--fail-on-error"]) == 0


def test_all_answers_for_a_plain_log_too(tmp_path, capsys):
    """The flag promised one line per log, and on a single log it printed the full report instead, so a caller looping
    over a directory got two different shapes of answer."""
    path = tmp_path / "job.log"
    path.write_text("2026-12-31T02:56:05.0000000Z ##[error]the build failed\n", encoding="utf-8")
    assert main([str(path), "--all"]) == 0
    out = capsys.readouterr().out
    assert out.strip() == f"{path}: 1 failure(s), 1 carrying a message"


def test_all_does_not_turn_an_empty_log_into_an_all_clear(tmp_path, capsys):
    """The one-line answer was printed before the empty check, so a log that failed to fetch answered "no failures" -
    the false all-clear this command refuses everywhere else."""
    path = tmp_path / "job.log"
    path.write_text("", encoding="utf-8")
    assert main([str(path), "--all"]) == 2
    assert "is empty" in capsys.readouterr().err


def test_all_does_not_call_a_job_clean_when_its_runner_named_failures(tmp_path, capsys):
    """A job that stops before GitHub writes its marker has no marker at all, and its runner summary is the whole record
    that it failed: the one-line answer said "no failures"."""
    import zipfile

    path = tmp_path / "logs.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "test.log",
            "2026-12-31T02:56:04.0000000Z FAILED tests/test_a.py::test_one - AssertionError\n"
            "2026-12-31T02:56:04.1000000Z 1 failed, 4 passed in 1.20s\n",
        )
    assert main([str(path), "--all", "--fail-on-error"]) == 1
    out = capsys.readouterr().out
    assert "no failures" not in out
    assert "named 1 failed test" in out


def test_all_skips_a_zip_directory_entry(tmp_path, capsys):
    """A zip written by a tool that stores folders carries an entry per folder, and reading one gives an empty log: the
    answer listed a job called "logs/" that holds nothing."""
    import zipfile

    path = tmp_path / "logs.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("logs/", "")
        archive.writestr("logs/lint.log", "2026-12-31T02:56:05.0000000Z ##[error]the lint step failed\n")
    assert main([str(path), "--all"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines() == ["logs/lint.log: 1 failure(s), 1 carrying a message"]


def test_all_answers_json_with_one_document(tmp_path, capsys):
    """A script reading a run wants one document it can parse, not one line of text per job."""
    import zipfile

    path = tmp_path / "logs.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("lint.log", "2026-12-31T02:56:05.0000000Z ##[error]the lint step failed\n")
        archive.writestr("test.log", "2026-12-31T02:56:05.0000000Z all good\n")
    assert main([str(path), "--all", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert [log["member"] for log in document["logs"]] == ["lint.log", "test.log"]
    assert document["logs"][0]["failures"][0]["message"] == "the lint step failed"
    assert document["logs"][1]["failures"] == []


def test_all_and_step_together_is_a_usage_error(tmp_path, capsys):
    """A step name belongs to one job: the same name means different things in different jobs, so filtering a whole run
    by it answers about a step that may exist in one log and not another."""
    import zipfile

    path = tmp_path / "logs.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("lint.log", "2026-12-31T02:56:05.0000000Z ##[error]the lint step failed\n")
    assert main([str(path), "--all", "--step", "Run pytest"]) == 2
    assert "--step" in capsys.readouterr().err


def test_all_answers_json_for_a_plain_log_too(tmp_path, capsys):
    """The one-line answer for a single log ignored --json and printed text, so a caller looping over saved logs got a
    document for a zip and prose for a file."""
    path = tmp_path / "job.log"
    path.write_text("2026-12-31T02:56:05.0000000Z ##[error]the build failed\n", encoding="utf-8")
    assert main([str(path), "--all", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert [log["member"] for log in document["logs"]] == [str(path)]
    assert document["logs"][0]["failures"][0]["message"] == "the build failed"


def test_a_run_document_holds_the_single_log_shape(tmp_path, capsys):
    """A caller writes one parser for both answers: the object inside `logs` must carry the same keys the single-log
    document has, plus the member it came from."""
    import zipfile

    path = tmp_path / "logs.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("lint.log", "2026-12-31T02:56:05.0000000Z ##[error]the lint step failed\n")
    assert main([str(path), "--all", "--json"]) == 0
    run_document = json.loads(capsys.readouterr().out)["logs"][0]
    plain = tmp_path / "job.log"
    plain.write_text("2026-12-31T02:56:05.0000000Z ##[error]the lint step failed\n", encoding="utf-8")
    assert main([str(plain), "--json"]) == 0
    single = json.loads(capsys.readouterr().out)
    assert set(single) | {"member"} == set(run_document)


def test_a_zip_with_no_log_in_it_is_an_input_error(tmp_path, capsys):
    """A zip that holds only folder entries answered with nothing at all and status 0, which a script reads as a run
    with no failures."""
    import zipfile

    path = tmp_path / "logs.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("logs/", "")
    assert main([str(path), "--all"]) == 2
    assert "holds no log" in capsys.readouterr().err
