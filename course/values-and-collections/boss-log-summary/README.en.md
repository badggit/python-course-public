# Boss: log summary by service

Now several services send their logs at once, and the on-call engineer wants to see the errors of
each one separately, instead of seeing them all mixed together.

This is the second step of the project `devkit`: you continue the same `logtools.py` in `work/devkit/`.

## Task

Two functions appear in `logtools.py`.

`parse_line(line: str) -> tuple[str, str, str, str] | None` parses one log line into the entry
`(timestamp, level, service, message)` or returns `None` if the line is not an entry.

- `timestamp` is the date and the time joined with one space: `"2026-01-05 09:00:01"`.
- `message` is the whole rest of the line with the spaces inside as they are, even double ones.
- The entry rules are the same as in the previous step, and in the same order. First, if
  `line.strip().startswith("#")` is true, the line is a comment and gives `None`, even if the fields
  fit. Then
  a line is an entry if `line.strip().split(maxsplit=4)` gives exactly 5 parts and the third part
  is one of the levels `DEBUG`, `INFO`, `WARN`, `ERROR`. Empty lines, an unknown level or a level
  in another case and lines of fewer than 5 fields also give `None`.

```python
parse_line("2026-01-05 09:00:01 INFO api request served in 12 ms")
# ('2026-01-05 09:00:01', 'INFO', 'api', 'request served in 12 ms')
parse_line("# ignored ERROR api message")
# None
```

The second line gives `None`, even though `split` gives 5 parts with `ERROR` in the third place:
it starts with `#`, and the comment is checked before the entry.

`summarize_by_service(text: str) -> dict[str, dict[str, int]]` counts the entries of each level
separately for each service.

- The keys of the outer dictionary are the services in alphabetical order. A service gets into the
  summary only if it has at least one entry.
- Each service has its own dictionary with all four levels in the order `DEBUG`, `INFO`, `WARN`,
  `ERROR`; a level without entries gives `0`.
- An empty text gives an empty dictionary `{}`.

```python
summarize_by_service(
    "2026-01-05 09:00:01 INFO worker job 88 started\n"
    "2026-01-05 09:00:02 ERROR billing payment declined\n"
)
# {'billing': {'DEBUG': 0, 'INFO': 0, 'WARN': 0, 'ERROR': 1},
#  'worker': {'DEBUG': 0, 'INFO': 1, 'WARN': 0, 'ERROR': 0}}
```

`count_levels` from the previous step stays and counts the same entries. It is handy when both
functions parse lines through `parse_line`.

## How to check

```sh
uv run pycourse start boss-log-summary
uv run pycourse check boss-log-summary
uv run pycourse hint boss-log-summary
```

The tests load `work/devkit/logtools.py`, and the sample log for them is in `tests/data/service.log`
of the exercise. The check of the previous step `uv run pycourse check boss-log-levels` must pass too.

## Moving on from the previous step

- Keep: the file `logtools.py` and the function `count_levels(text: str) -> dict[str, int]` with the
  same behavior.
- Add: in `logtools.py` the functions `parse_line(line: str) -> tuple[str, str, str, str] | None`
  and `summarize_by_service(text: str) -> dict[str, dict[str, int]]`. `parse_line` returns the
  tuple `(timestamp, level, service, message)`, and for an empty, commented out or invalid line,
  `None`. `summarize_by_service` returns the services in alphabetical order; each service has all
  four levels `DEBUG`, `INFO`, `WARN`, `ERROR` in this order, and a level without entries has the
  value `0`.
- Move your project to `work/devkit/` yourself; `pycourse start boss-log-summary --scaffold` gives a
  scaffold with stubs only and does not touch your files. If `work/devkit/logtools.py` already
  exists, `start` does not overwrite it: add the new functions to your file.
