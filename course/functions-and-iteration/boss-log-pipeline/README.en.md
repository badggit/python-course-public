# Boss: log entry pipeline

The logs have grown to gigabytes, and you can no longer read them whole into memory: the on-call
engineer needs a pipeline that takes the lines of an open file one at a time and passes on the
needed entries right away, and for short exports a ranking of the services that log the most
errors.

This is the third step of the project `devkit`: you continue the same `logtools.py` in
`work/devkit/`.

## Task

Three functions appear in `logtools.py`. Import the types for the signatures like this:

```python
from collections.abc import Collection, Iterable, Iterator
```

`iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]` is a generator of
entries.

- `lines` is any iterable source of lines: a list, an open file, another generator. Lines may end
  with `\n`.
- Each line is parsed by the rules of `parse_line`; lines that are not entries are skipped
  silently.
- The generator is lazy: the call itself reads nothing, and each request for the next entry reads
  from `lines` exactly as many lines as needed to reach it (the skipped lines before it and the
  entry itself).

```python
records = iter_records(
    ["# header", "2026-01-05 09:00:01 INFO api request served in 12 ms"]
)
next(records)
# ('2026-01-05 09:00:01', 'INFO', 'api', 'request served in 12 ms')
```

`filter_records(records: Iterable[tuple[str, str, str, str]], *, levels: Collection[str] | None = None, service: str | None = None) -> Iterator[tuple[str, str, str, str]]`
selects entries and is a generator too.

- `levels` and `service` are passed only by name: `filter_records(records, levels={"ERROR"})`.
  The positional call `filter_records(records, {"ERROR"})` gives a `TypeError`.
- An entry passes if its level is in `levels` and its service equals `service`. `None` means
  "no such filter", and an empty collection `levels` lets no entry through.
- The order of the entries is kept.

Together `iter_records` and `filter_records` walk over an open file line by line and do not keep
it in memory:

```python
with open("app.log", encoding="utf-8") as log:
    for record in filter_records(iter_records(log), levels={"ERROR"}):
        print(record)
```

`top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]` is a separate
operation on a text that is already read into memory as a whole. It returns pairs
`(service, count)` for the services that have at least one entry of the level `level`.

- Sorting: by the number of entries from the largest to the smallest, with an equal number by the
  service name from A to Z.
- The list has at most `limit` pairs; `limit` less than 1 gives a `ValueError`.
- If no entries match the requested level, return an empty list `[]`.

```python
top_services(
    "2026-01-05 09:00:01 ERROR worker job 88 failed\n"
    "2026-01-05 09:00:02 ERROR api upstream returned 502\n"
    "2026-01-05 09:00:03 ERROR api upstream returned 503\n"
    "2026-01-05 09:00:04 ERROR billing payment declined\n",
    "ERROR",
)
# [('api', 2), ('billing', 1), ('worker', 1)]
```

`parse_line`, `count_levels` and `summarize_by_service` keep their earlier behavior. It is
convenient when all functions that read a text go through `iter_records`.

## How to check

```sh
uv run pycourse start boss-log-pipeline
uv run pycourse check boss-log-pipeline
uv run pycourse hint boss-log-pipeline
```

The tests load `work/devkit/logtools.py`, and a sample log for them is in `tests/data/service.log`
of the exercise. The checks of the earlier steps `uv run pycourse check boss-log-levels` and
`uv run pycourse check boss-log-summary` must pass too.

## Moving on from the previous step

- Stays: the file `logtools.py` and the functions `count_levels(text: str) -> dict[str, int]`,
  `parse_line(line: str) -> tuple[str, str, str, str] | None` and
  `summarize_by_service(text: str) -> dict[str, dict[str, int]]` with the same behavior.
- New: in `logtools.py` the import `from collections.abc import Collection, Iterable, Iterator`
  and the functions `iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]`,
  `filter_records(records: Iterable[tuple[str, str, str, str]], *, levels: Collection[str] | None = None, service: str | None = None) -> Iterator[tuple[str, str, str, str]]`
  and `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]`.
  `iter_records` and `filter_records` are generators: they yield entries in the format of
  `parse_line` `(timestamp, level, service, message)` in the original order. `top_services` returns
  at most `limit` pairs `(service, count)` for the level `level`: by descending `count`, with ties
  by ascending service name; with `limit < 1` a `ValueError`.
- Move your project into `work/devkit/` yourself; `pycourse start boss-log-pipeline --scaffold`
  gives a scaffold with stubs only and does not touch your files. If `work/devkit/logtools.py`
  already exists, `start` does not overwrite it: add the new functions to your file.
