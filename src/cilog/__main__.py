"""The command: read one log, print what failed.

Exit status is the interface. `0` means the log was read and the report is on stdout, whatever it found: this tool
answers a question, it does not fail a build. `2` means the input could not be read or the arguments were wrong.
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

from cilog import __version__
from cilog.detail import Detail, first_reason, last_line_before_marker
from cilog.parse import clean, shorten
from cilog.render import markdown
from cilog.signatures import counts
from cilog.summary import Summary, summary
from cilog.triage import ERROR_MARKER, Failure, failures, step_lines, step_names

__all__ = ["main"]


def _report(
    found: list[Failure],
    repeat: list[tuple[str, int]],
    reason: Detail | None,
    max_failures: int = 3,
    tested: Summary | None = None,
    last_line: Detail | None = None,
    truncated: bool = False,
    step: str = "",
    line_length: int = 400,
) -> str:
    marked = [failure for failure in found if not failure.generic]
    if not found and reason is None and tested is None:
        # A log that stops before the job finished carries no marker and no reason, and saying nothing failed would read
        # as a passing job.
        return "no failures in the log" + (
            "\nthis log carries no exit marker, so it may be truncated" if truncated else ""
        )
    where = f" in step {step!r}" if step else " in the log"
    if found:
        lines = [f"{len(found)} failure(s){where}, {len(marked)} carrying a message"]
    else:
        # A zero count above a reason reads as nothing failed, and the reason is the answer the caller came for.
        lines = ["no failure carries a marker here, so the reason below is the one to read"]
    if marked:
        first = marked[0]
        where = f" in step {first.step!r}" if first.step else ""
        lines.append("")
        lines.append(f"first (line {first.line_number}){where}: {shorten(first.message, line_length)}")
        lines.extend(f"    {shorten(line, line_length)}" for line in first.context)
        rest = marked[1:max_failures]
        if rest:
            lines.append("")
            lines.append("also:")
            lines.extend(f"    line {failure.line_number}: {shorten(failure.message, line_length)}" for failure in rest)
    elif tested is not None:
        lines.append("")
        lines.append(
            f"the runner named {len(tested.failed)} failed test(s)" + (f": {tested.totals}" if tested.totals else "")
        )
        lines.extend(f"    {name}" for name in tested.failed[:max_failures])
    elif reason is not None:
        lines.append("")
        lines.append(f"first (line {reason.line_number}, not marked): {shorten(reason.message, line_length)}")
        lines.extend(f"    {shorten(line, line_length)}" for line in reason.context)
    elif last_line is not None:
        lines.append("")
        lines.append(
            f"last line before the exit (line {last_line.line_number}): {shorten(last_line.message, line_length)}"
        )
        lines.extend(f"    {shorten(line, line_length)}" for line in last_line.context)
    else:
        lines.append("")
        lines.append(
            "no failure carries a message: the log holds only the exit-code markers, so the reason is above them"
        )
    steps = Counter(failure.step for failure in marked if failure.step)
    if len(steps) > 1:
        lines.append("")
        lines.append("steps: " + ", ".join(f"{name} ({count})" for name, count in steps.most_common()))
    if truncated:
        lines.append("")
        lines.append("this log carries no exit marker, so it may be truncated and the answer may be incomplete")
    if repeat:
        lines.append("")
        lines.append("repeated:")
        lines.extend(f"    {count} x {shorten(name, line_length)}" for name, count in repeat)
    return "\n".join(lines)


def _document(
    found: list[Failure],
    reason: Detail | None,
    last_line: Detail | None,
    tested: Summary | None,
    repeat: list[tuple[str, int]],
    truncated: bool,
    step: str = "",
) -> dict[str, object]:
    """The JSON document, built in one place so every path that answers with JSON answers in the same shape."""
    return {
        "tool": "ci-log-triage",
        "version": __version__,
        "step": step,
        "failures": [
            {
                "line": failure.line_number,
                "step": failure.step,
                "message": failure.message,
                "generic": failure.generic,
                "context": list(failure.context),
            }
            for failure in found
        ],
        "detail": None
        if reason is None
        else {
            "line": reason.line_number,
            "message": reason.message,
            "context": list(reason.context),
        },
        "last_line": None
        if last_line is None
        else {
            "line": last_line.line_number,
            "message": last_line.message,
            "context": list(last_line.context),
        },
        "steps": dict(Counter(failure.step for failure in found if failure.step and not failure.generic).most_common()),
        "runner_summary": None if tested is None else {"failed": list(tested.failed), "totals": tested.totals},
        "signatures": [[name, count] for name, count in repeat],
        "truncated": truncated,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ci-log-triage", description=__doc__)
    parser.add_argument("log", type=Path, help="a saved job log, as GitHub serves it, or - for stdin")
    parser.add_argument("--context", type=int, default=3, help="how many lines before a failure to print (default 3)")
    parser.add_argument("--signatures", type=int, default=5, help="how many repeated signatures to print (default 5)")
    parser.add_argument("--max", type=int, default=3, help="how many failures to list (default 3)")
    parser.add_argument("--step", help="only report the failures that came from this step")
    parser.add_argument("--member", help="which log to read from a zip that holds more than one")
    parser.add_argument("--all", action="store_true", help="report every log a zip holds, one line each")
    parser.add_argument(
        "--line-length",
        type=int,
        default=400,
        help="cut a printed log line at this many characters, 0 for no cut (default 400)",
    )
    parser.add_argument("--version", action="version", version=f"ci-log-triage {__version__}")
    parser.add_argument("--json", action="store_true", help="write one JSON document instead of the report")
    parser.add_argument("--markdown", action="store_true", help="write the report as Markdown, for a pull request")
    parser.add_argument(
        "--fail-on-error",
        action="store_true",
        help="exit 1 when the log carries a failure, for a script that branches on the answer",
    )
    args = parser.parse_args(argv)
    if args.step is not None and not args.step.strip():
        # A caller building the argument from a variable can pass an empty string, and the report would answer as though
        # a step had been named while showing the job-level failures.
        print("ci-log-triage: --step needs a step name", file=sys.stderr)
        return 2
    if args.all and args.step:
        # A step name belongs to one job, so the same name can exist in one log of a run and not in another.
        print("ci-log-triage: --all answers for the whole run, so it takes no --step", file=sys.stderr)
        return 2
    if args.all and args.markdown:
        # The Markdown report is written for one failure and its context, which a table of jobs is not.
        print("ci-log-triage: --all answers as text or as JSON, not as Markdown", file=sys.stderr)
        return 2
    if args.json and args.markdown:
        # Each one replaces the report, so honouring both silently would drop one request and answer as if it had not
        # been made.
        print("ci-log-triage: --json and --markdown each replace the report, so pass one of them", file=sys.stderr)
        return 2

    if str(args.log) == "-":
        # A job log is usually piped in from the command that fetched it, so reading stdin is the natural spelling.
        # GitHub serves a job log gzip-compressed, so what arrives on stdin is compressed as often as what is saved.
        buffer = getattr(sys.stdin, "buffer", None)
        if buffer is None:
            text = sys.stdin.read()
        else:
            raw = buffer.read()
            if raw[:2] == b"\x1f\x8b":
                try:
                    raw = gzip.decompress(raw)
                except (OSError, EOFError) as error:
                    print(f"ci-log-triage: cannot decompress stdin: {error}", file=sys.stderr)
                    return 2
            text = raw.decode("utf-8", errors="replace")
    else:
        try:
            raw = args.log.read_bytes()
        except OSError as error:
            print(f"ci-log-triage: cannot read {args.log}: {error.strerror or error}", file=sys.stderr)
            return 2
        if raw[:2] == b"PK":
            # GitHub serves a job's log as a zip, so the file a caller saves from the API is a zip, not a log.
            try:
                with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                    members = archive.namelist()
                    if args.member is not None:
                        if args.member not in members:
                            shown = ", ".join(members[:5])
                            print(
                                f"ci-log-triage: {args.log} holds no log named {args.member!r}; it holds {shown}",
                                file=sys.stderr,
                            )
                            return 2
                        raw = archive.read(args.member)
                    elif args.all:
                        # A zip written by a tool that stores folders carries an entry per folder, and reading one gives
                        # an empty log that would be listed as a job.
                        logs = [
                            (name, archive.read(name).decode("utf-8", errors="replace"))
                            for name in members
                            if not name.endswith("/")
                        ]
                        if not logs:
                            # An empty answer with status 0 reads as a run with no failures, which is the one thing
                            # this command must never say by accident.
                            print(f"ci-log-triage: {args.log} holds no log to read", file=sys.stderr)
                            return 2
                        return _answer_for_run(logs, args)
                    elif len(members) != 1:
                        # A run's zip holds one log per job, and reading the first would answer about another job.
                        shown = ", ".join(members[:5])
                        print(
                            f"ci-log-triage: {args.log} holds {len(members)} logs, so name one with --member: {shown}",
                            file=sys.stderr,
                        )
                        return 2
                    else:
                        raw = archive.read(members[0])
            except (zipfile.BadZipFile, OSError) as error:
                print(f"ci-log-triage: cannot unzip {args.log}: {error}", file=sys.stderr)
                return 2
        if raw[:2] == b"\x1f\x8b":
            # A log kept for later is usually kept compressed; reading it here is a step this tool can take itself.
            try:
                raw = gzip.decompress(raw)
            except (OSError, EOFError) as error:
                # A download that stopped early ends the stream without its marker, which is EOFError rather than
                # OSError: both mean the same thing to the reader.
                print(f"ci-log-triage: cannot decompress {args.log}: {error}", file=sys.stderr)
                return 2
        text = raw.decode("utf-8", errors="replace")

    return _answer(text, args)


def _headline(text: str) -> str:
    """One line saying what a log holds, for a report over every log a zip carries."""
    lines = text.splitlines()
    found = failures(lines, context=0)
    if not found:
        # A job that stopped before GitHub wrote its marker has no marker at all, and its runner summary is the whole
        # record that it failed: answering "no failures" there is the false all-clear this command refuses elsewhere.
        tested = summary(lines)
        if tested is not None:
            return f"no marker, but the runner named {len(tested.failed)} failed test(s)"
        reason = first_reason(lines, context=0)
        if reason is not None:
            return f"no marker; its own lines say: {shorten(reason.message)}"
        return "no failures"
    marked = [failure for failure in found if not failure.generic]
    return f"{len(found)} failure(s), {len(marked)} carrying a message"


def _answer_for_run(logs: list[tuple[str, str]], args: argparse.Namespace) -> int:
    """Report on every log a run holds: one line each as text, or one document under --json."""
    failed = False
    documents: list[dict[str, object]] = []
    for name, text in logs:
        lines = text.splitlines()
        headline = _headline(text)
        failed = failed or headline != "no failures"
        if not args.json:
            print(f"{name}: {headline}")
            continue
        found = failures(lines, context=max(0, args.context))
        document = _document(
            found,
            first_reason(lines, context=max(0, args.context)),
            last_line_before_marker(lines, context=max(0, args.context)),
            summary(lines),
            counts(failure.message for failure in found if not failure.generic)[: max(0, args.signatures)],
            not any(clean(line).startswith(ERROR_MARKER) for line in lines),
            args.step or "",
        )
        documents.append({"member": name, **document})
    if args.json:
        print(json.dumps({"logs": documents}, indent=2))
    # A script branching on "did this run fail" needs the run's answer, not the last job's.
    return 1 if args.fail_on_error and failed else 0


def _answer(text: str, args: argparse.Namespace) -> int:
    """Report on one log and say what the exit status is."""
    if not text.strip():
        # An empty log means the fetch failed, not that the job passed: reporting no failures would be a false all-clear.
        print(f"ci-log-triage: {args.log} is empty, so there is nothing to read", file=sys.stderr)
        return 2
    if args.all:
        # One shape of answer whatever was passed: a caller looping over saved logs should not have to tell a zip from
        # a single log, in the text or in the document.
        return _answer_for_run([(str(args.log), text)], args)
    truncated = not any(clean(line).startswith(ERROR_MARKER) for line in text.splitlines())

    found = failures(text.splitlines(), context=max(0, args.context))
    if args.step:
        # A job with a lint failure and a test failure is two conversations; a caller reading one wants the other gone.
        found = [failure for failure in found if failure.step == args.step]
        if not found:
            # A step the log names and that failed nothing answers the question; only a step the log never names is the
            # caller's mistake, and the two used to arrive as the same error.
            names = step_names(text.splitlines())
            if not any(step == args.step for step in names):
                # A caller who typed part of a name is one hint away from the exact spelling; the log has it.
                close = [name for name in names if args.step.lower() in name.lower()]
                if close:
                    hint = f"; did you mean {close[0]!r}"
                elif names:
                    # A real job opens dozens of groups, and listing them all buried the error it was meant to help with.
                    shown = ", ".join(repr(name) for name in names[:5])
                    hint = f"; it names {len(names)} steps, starting with {shown}"
                else:
                    hint = ""
                print(f"ci-log-triage: no step named {args.step!r} in this log{hint}", file=sys.stderr)
                return 2
            # A step can fail without GitHub marking a message: when its own lines name a reason, the report below
            # carries that reason rather than telling the reader the step carried no failure.
            scoped_reason = first_reason(step_lines(text.splitlines(), args.step), context=max(0, args.context))
            if scoped_reason is None:
                if args.json:
                    print(json.dumps(_document([], None, None, None, [], truncated, args.step), indent=2))
                    return 0
                print(f"step {args.step!r} carries no failure")
                # Nothing failed in the step asked about, so there is nothing for --fail-on-error to fail on.
                return 0
    # With a step named, everything below reads that step's own lines: a reason taken from the whole log would be
    # attributed to the step the reader asked about.
    scoped = step_lines(text.splitlines(), args.step) if args.step else text.splitlines()
    reason = first_reason(scoped, context=max(0, args.context))
    last_line = last_line_before_marker(scoped, context=max(0, args.context))
    tested = summary(scoped)
    # Every failing step ends with the same exit-code marker, so counting it would put a line in the report that is
    # always there and never says anything.
    repeat = counts(failure.message for failure in found if not failure.generic)[: max(0, args.signatures)]

    if args.json:
        document = _document(found, reason, last_line, tested, repeat, truncated, args.step or "")
        print(json.dumps(document, indent=2))
        return 1 if args.fail_on_error and (found or reason is not None or tested is not None) else 0
    if args.markdown:
        steps = Counter(failure.step for failure in found if failure.step and not failure.generic).most_common()
        print(
            markdown(
                found,
                repeat,
                steps,
                reason,
                tested,
                last_line,
                max(0, args.max),
                truncated,
                args.step or "",
                max(0, args.line_length),
            )
        )
        return 1 if args.fail_on_error and (found or reason is not None or tested is not None) else 0
    # `--max 0` means no failure listed beyond the headline, the way `--signatures 0` means no signature.
    print(
        _report(
            found,
            repeat,
            reason,
            max(0, args.max),
            tested,
            last_line,
            truncated,
            args.step or "",
            max(0, args.line_length),
        )
    )
    if args.fail_on_error and (found or reason is not None or tested is not None):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
