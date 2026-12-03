# Version order

This continues the mini-editor from the lesson about `@dataclass`: the same `Version`, but now you
write the class, and the tests check the comparisons and bad version strings.

## Task

In the file `solution.py` write:

- `@dataclass(order=True) class Version` with the fields `major: int`, `minor: int` and `patch: int`
  in this order. Versions are compared by numbers: `1.10.0` is greater than `1.9.3`, and `0.9.0` is
  less than `0.10.0`;
- the function `parse_version(text: str) -> Version`, which parses a string of the form
  `MAJOR.MINOR.PATCH`.

Parsing rules:

- Whitespace characters at both ends of the string do not matter: the string is first cleaned
  with `strip()`.
- There are exactly three parts, separated by dots. Each part is one to nine digits `0-9`. Leading
  zeros are allowed: `1.02.0` gives `Version(1, 2, 0)`.
- Any other string is a `ValueError`: `1.2`, `1.2.3.4`, `1..0`, `v1.2.3`, `1.-2.0`, `1. 2.0`,
  `1.1234567890.0` (ten digits).
  `int()` itself accepts `"+2"`, `" 2"` and `"1_0"`, so a check through `int()` alone is not
  enough.

```python
parse_version("1.10.0")
# Version(major=1, minor=10, patch=0)
sorted([parse_version("1.10.0"), parse_version("1.2.0")])
# [Version(major=1, minor=2, patch=0), Version(major=1, minor=10, patch=0)]
parse_version("1.2")
# ValueError
```

Do not compare version strings: strings are compared character by character, and `"1.10.0"`
would come out less than `"1.2.0"`. Your own `__lt__` with `order=True` is not needed: dataclass
writes all four comparisons itself, and it rejects a class that already has `__lt__` with
`TypeError`.

## How to check

```sh
uv run pycourse start version-ordering
uv run pycourse check version-ordering
uv run pycourse hint version-ordering
```

`start` creates `work/version-ordering/solution.py` with a stub. The line
`raise NotImplementedError` in it stops a call of the unfinished function; it is not the
`NotImplemented` of comparison methods. Replace this line with your implementation.
