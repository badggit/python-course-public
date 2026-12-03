# Fix the traceback

The on-call engineer wrote a script for a log report, and it crashes on the very first line of the
summary. You need to read the traceback and fix the function.

## Task

The file `solution.py` already has the function `summary_line(level: str, count: int) -> str`, but
it crashes. Run the check and find the report about the failed test in its output. The last line of
the whole output is the summary `3 failed`, and what you need is higher up, in the details
of the failure:

```text
>       return level + ": " + count + " lines"
               ^^^^^^^^^^^^^^^^^^^^
E       TypeError: can only concatenate str (not "int") to str

solution.py:3: TypeError
```

The sign `>` marks the line of code that failed, the line with `E` names the exception type and the
message, and `solution.py:3` is the file and the line number.

The function must return a summary line for a log level:

- `summary_line("ERROR", 3)` - `"ERROR: 3 lines"`;
- `summary_line("WARN", 0)` - `"WARN: 0 lines"`;
- `summary_line("ERROR", 1)` - `"ERROR: 1 line"`: for one line the word is singular.

`level` is one of the levels `DEBUG`, `INFO`, `WARN`, `ERROR`, and `count` is an integer not less
than zero.

## How to check

```sh
uv run pycourse start fix-the-traceback
uv run pycourse check fix-the-traceback
uv run pycourse hint fix-the-traceback
```

`start` creates `work/fix-the-traceback/solution.py` with the crashing version of the function. In
the output of `check` every failed test has a block with `>`, the line `E` and `solution.py:3`.
