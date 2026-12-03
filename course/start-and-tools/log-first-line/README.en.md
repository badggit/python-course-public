# The first log line

This is the continuation of the mini-editor from the first lesson: the same function, but now it
is checked by the tests of the kit, and they include edge cases.

## Task

In the file `solution.py` write the function `first_line(text: str) -> str`. It gets the whole text
of the log and returns the first non-empty line without whitespace characters at both ends: spaces,
tabs and other characters that `strip()` removes, for example `\v` and `\f`. A line of whitespace
characters only counts as empty. If there are no non-empty lines at all, the function returns an
empty string `""`.

The log line format:

```text
DATE TIME LEVEL SERVICE MESSAGE
2026-01-05 09:00:01 INFO api request served in 12 ms
```

- Lines end with `\n` or `\r\n`. Cut the text with `text.split("\n")`, and `strip()` removes the
  `\r` at the end of a line. `splitlines()` also cuts at `\v`, `\f` and `\u2028`, while by the
  contract a line ends only at `\n`.
- Spaces inside a line stay as they are; only the ends are removed.
- The fields of the line are not parsed here: you need the whole line itself.

```python
first_line("\n   \n  2026-01-05 09:00:01 INFO api ok  \nnext line\n")
# '2026-01-05 09:00:01 INFO api ok'
first_line("\n  \n")
# ''
first_line("\vINFO\f")
# 'INFO'
```

## How to check

```sh
uv run pycourse start log-first-line
uv run pycourse check log-first-line
uv run pycourse hint log-first-line
```

`start` creates `work/log-first-line/solution.py` with a stub. A sample log for the tests is in
`tests/data/service.log` of the exercise: it has empty lines at the start and spaces at both ends.
