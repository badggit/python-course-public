# First element or None

A short task on generics from the lesson about generics: the function works with a sequence of
any elements, and the type of the result follows the type of the elements.

## Task

In the file `solution.py` write the function

```python
def first_or_none[T](items: Sequence[T]) -> T | None:
```

where `Sequence` is imported from `collections.abc` (the starter file already has this).

- For a non-empty sequence the function returns its first element `items[0]`.
- For an empty sequence it returns `None` and does not raise `IndexError`.
- The tests pass a list, a tuple, a string and `range`: all of them are a `Sequence`. A string is
  a sequence of its characters, so for `"api"` the result is `"a"`.
- The first element is returned even if it is falsy: `0` or an empty string.

```python
first_or_none(["api", "billing"])
# 'api'
first_or_none([])
# None
first_or_none([0, 1])
# 0
```

The test also checks that the function is declared exactly as a generic one: it has one type
parameter `T`, and the return type is `T | None`.

## How to check

```sh
uv run pycourse start generic-first
uv run pycourse check generic-first
uv run pycourse hint generic-first
```

`start` creates `work/generic-first/solution.py` with a stub.
