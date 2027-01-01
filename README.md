# ci-log-triage

A CI job log is mostly noise: thousands of lines that succeeded, wrapped around the twenty that did not. Reading it by
hand costs ten minutes and the answer is usually one line.

This tool reads a saved log and prints what failed, with the context that line needs, and groups the errors that repeat
so a hundred red tests read as one problem.
