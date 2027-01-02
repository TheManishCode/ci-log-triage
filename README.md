# ci-log-triage

A CI job log is mostly noise: thousands of lines that succeeded, wrapped around the twenty that did not. Reading it by
hand costs ten minutes and the answer is usually one line.

`ci-log-triage` reads a saved job log and prints what failed, the lines that failure needs to be read, and the failures
that repeat with one signature each, so a hundred red tests read as one problem.

## What it does with a real log

This is the output for a GitHub Actions job that failed on a Playwright accessibility check. The step was marked only
with an exit code, so the reason had to be found in the lines above it:

```
$ ci-log-triage job.log --context 2
1 failure(s) in the log, 0 carrying a message

first (line 1787, not marked): Error: /runs/new step 1
    ✓  41 [desktop] › e2e/xss.spec.ts:64:1 › a hostile next= parameter never becomes a redirect to another site (1.3s)
    1) [desktop] › e2e/a11y.spec.ts:19:1 › signed-in screens, every New run step, the run page (live, replay, drawer) and admin have no axe violations

repeated:
    1 x Process completed with exit code <n>.
```

## How it reads a log

- The timestamp GitHub puts in front of every line is dropped, and so is ANSI colour. The `##[...]` markers are not:
  they are how a failure is spelled.
- A `##[error]` line that says something is the failure. A `##[error]` line that only reports the exit code is kept but
  marked as carrying no detail, because it says nothing the reader did not already know.
- When no marker carries a reason, the first line that reads as one is reported instead: `Error:`, `FAILED`, `fatal:`,
  `Traceback`, `AssertionError`. The first, not the last: later lines are usually consequences, or a note about where the
  report was written.
- When nothing matches, the last line the log printed before it marked the exit is offered instead. An audit gate says
  `vulnerable: npm:ws@8.23.2: ...`, which no pattern knows, and showing that line beats telling the reader to look upwards.
- When the failures come from more than one step, the report counts them per step, so three failures in two steps read
  as two things to fix rather than three.
- A signature keeps the words of a message and replaces what varies between instances - numbers and paths - so the
  count next to it is how many times the same problem happened.

- When the runner printed its own summary (`FAILED tests/test_a.py::test_one - ...` and `2 failed, 40 passed`), that
  is reported instead of one line of it: a log can stop before GitHub writes its marker, and then the summary is the
  whole record of what failed.

## Reading a log from a pipe

`ci-log-triage -` reads the log from stdin, which is what a pipeline wants:

```
gh run view --log-failed 12345 | ci-log-triage -
```

A log kept for later is usually kept compressed: `ci-log-triage job.log.gz` reads it, and so does a gzip on stdin.

`--markdown` writes the same report as a Markdown document, for pasting into a pull request.

`--max N` bounds how many failures are listed (default 3, and `0` lists none beyond the headline), `--context N` how
many lines before the first one (default 3), and `--signatures N` how many repeated signatures are printed (default 5).

`--step NAME` narrows the whole report to one step: its failures, its own unmarked reason, and its runner summary. A
step that ran and failed nothing answers "carries no failure" and exits `0`, because that is an answer to the question
asked. Only a step the log never names is the caller's mistake, and then the message names the step it thinks was meant.
A step that failed without GitHub marking a message is reported by its own reason.

`--json` and `--markdown` each replace the report, so asking for both is a usage error rather than a silent choice
between them.

## Exit status

`0` when the log was read, whatever it found: this tool answers a question, it does not fail a build. `2` when the log
cannot be read or the arguments are wrong, and `2` also for a log with nothing in it: an empty log means the fetch
failed, and reporting no failures for it would be a false all-clear. `--fail-on-error` changes the first of those to `1` when the log carries a
failure, for a script that wants a status it can branch on.

## Output

The report cuts a line at 400 characters and says how many it left out; `--line-length N` moves that cut, and `0`
prints the line whole. `--json` always keeps the whole line, because cutting it is a choice about reading, not about the
data.

A log saved from the API is a zip, so a zip is read: one that holds a single log is read as it is, and a run's zip, which
holds one log per job, needs `--member NAME` so the answer is about the job that was asked for.

`--all` answers for the whole run instead, and refuses `--step` with it, because a step name belongs to one job and the
same name can exist in one log of a run and not in another. It one line per job, naming each log and what it holds, so "which job failed"
is one command rather than one per job. It works on a single log too, and with `--fail-on-error` it exits `1` when any
job in the run failed. With `--json` it answers as one document holding a `logs` array, one object per job in the same
shape the single-log document has.

`--json` writes one document, and the same keys every time: `failures`, the unmarked `detail` when there is one,
`last_line`, `steps`, `runner_summary`, `signatures`, `truncated` when the log carries no exit marker and may have been
cut short, and `step` when the report was narrowed to one. A caller parsing it never has to guess whether a key is
missing because nothing was found or because the shape changed.
