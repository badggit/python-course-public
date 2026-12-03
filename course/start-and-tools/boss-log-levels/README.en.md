# Boss: log level counter

The on-call engineer sent a service log and asks how many errors are in it, and you start your own
`devkit` and first of all write a level counter.

This is the first step of the project `devkit`. It grows until the end of the course in one folder
`work/devkit/`: each subsequent boss adds new functions and files to it.

## Task

In the file `logtools.py` write the function `count_levels(text: str) -> dict[str, int]`. It gets
the whole text of the log and returns the number of entries of each level.

The log line format:

```text
DATE TIME LEVEL SERVICE MESSAGE
2026-01-05 09:00:01 INFO api request served in 12 ms
```

- Log lines end with `\n` or `\r\n` (`strip()` removes the `\r` before `\n`); a single `\r` is not
  part of the contract. Cut the given string `text` with `text.split("\n")`: `splitlines()` also
  cuts at `\v`, `\f` and `\u2028`, and a file read line by line does not do that.
- Fields are separated by whitespace characters (spaces, tabs), and there can be several of them
  between fields. `MESSAGE` is the whole rest of the line; it can contain spaces.
- Levels: `DEBUG`, `INFO`, `WARN`, `ERROR`, only in upper case.
- The checks go in this order. First, if `line.strip().startswith("#")` is true, the line is a
  comment and is skipped, even if its fields fit: `# ignored ERROR api message` gives 5 parts with `ERROR`
  in the third place, but it is not an entry. Then a line is an entry if
  `line.strip().split(maxsplit=4)` gives exactly 5 parts and the third part is one of the four
  levels. Leading and trailing whitespace does not affect this check.
- Everything else is skipped silently: empty lines and lines of spaces only, an unknown level
  (`WARNING`) or a level in another case (`info`), lines of fewer than 5 fields. The date and the time
  are not checked.

The result is a dictionary that always has all four keys in the order `DEBUG`, `INFO`, `WARN`,
`ERROR`; a level without entries gives `0`. The key order of a `dict` is the insertion order, as
for `Map` in JS. But reading a missing key behaves differently: in Node `counts.get("WARN")` of an
empty `Map` returns `undefined`, while in Python `counts["WARN"]` without such a key raises
`KeyError`.

```python
count_levels("2026-01-05 09:00:01 INFO api request served in 12 ms\n")
# {'DEBUG': 0, 'INFO': 1, 'WARN': 0, 'ERROR': 0}
```

## How to check

```sh
uv run pycourse start boss-log-levels
uv run pycourse check boss-log-levels
uv run pycourse hint boss-log-levels
```

`start` creates `work/devkit/logtools.py` with a stub. The tests load exactly this file, and a
sample log for them is in `tests/data/service.log` of the exercise.

## Moving on from the previous step

- New: the file `logtools.py` with the function `count_levels(text: str) -> dict[str, int]`. The
  dictionary always has the keys `DEBUG`, `INFO`, `WARN`, `ERROR` in exactly this order, the values
  are integers `int`, and a level without entries has the value `0`.
- This is the first step, there is nothing to move yet. In the next steps move your project into
  `work/devkit/` yourself; `pycourse start boss-log-levels --scaffold` gives a scaffold with stubs
  only and does not touch your files.
