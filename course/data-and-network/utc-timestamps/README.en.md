# Time in UTC

This continues the mini-editor from the lesson about datetime: the same function, but now the kit
tests also check the edge cases.

## Task

In the file `solution.py` write the function `to_utc(text: str) -> str`. It gets an ISO 8601
timestamp with an offset from UTC and returns the same moment in UTC as a `datetime.isoformat()`
string.

- The offset can be anything: `+02:00`, `-05:00`, `+05:30` or `Z`. The answer always has the
  offset `+00:00`, even for `Z` in the input.
- The moment is moved, not relabeled: `10:00+02:00` is `08:00` in UTC. If the time crosses
  midnight, the date changes too.
- The precision of `datetime` is microseconds. `isoformat()` writes nonzero fractions of a second
  with six digits: `10:00:00.250+02:00` gives `08:00:00.250000+00:00`, and it does not write zero
  ones at all.
- A timestamp without an offset, for example `2026-03-01T10:00:00`, does not name a moment:
  `ValueError`. `astimezone(UTC)` does not raise an error for it, it silently takes the local zone
  of the machine, so you check `tzinfo` yourself.
- Text that is not a timestamp also gives `ValueError`. The input is a format that
  `datetime.fromisoformat` understands. Edge dates whose moment in UTC falls outside the years
  1-9999 (`datetime` cannot store them) are not tested.

```python
to_utc("2026-03-01T10:00:00+02:00")
# '2026-03-01T08:00:00+00:00'
to_utc("2026-03-01T23:30:00-05:00")
# '2026-03-02T04:30:00+00:00'
to_utc("2026-03-01T10:00:00")
# ValueError
```

## How to check

```sh
uv run pycourse start utc-timestamps
uv run pycourse check utc-timestamps
uv run pycourse hint utc-timestamps
```

`start` creates `work/utc-timestamps/solution.py` with a stub.
