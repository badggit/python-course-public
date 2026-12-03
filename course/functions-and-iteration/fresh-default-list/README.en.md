# A new default list

This continues the mini-editor from the lesson about mutable default values: the same function,
but now the tests of the kit check it.

## Task

In the file `solution.py` write the function `add_tag(tag: str, tags: list[str] | None = None) -> list[str]`.

- If the list `tags` is passed, the function adds `tag` to its end and returns this same list, not
  a copy. Even if you pass an empty list, the function updates it in place.
- If `tags` is not passed or is `None`, the function returns a new list of one `tag`. Every such
  call gets its own list: tags of earlier calls do not show up in it.

`a is b` checks whether both names point to the same object.

```python
add_tag("api")
# ['api']
add_tag("db")
# ['db']
tags = ["api"]
add_tag("db", tags) is tags
# True
```

## How to check

```sh
uv run pycourse start fresh-default-list
uv run pycourse check fresh-default-list
uv run pycourse hint fresh-default-list
```

`start` creates `work/fresh-default-list/solution.py` with a stub.
