# Log to stderr

This continues the lesson "stdout is the protocol channel": the stdout of an MCP server is read by
the client, so debugging and logs are written to stderr.

## Task

In the file `solution.py` write the function `report(message: str) -> None`. It writes `message`
to stderr as one line: the text and the newline `\n` at the end. The function writes nothing to
stdout and returns nothing (`None`).

- `message` is the text of one line: it has no newlines, but it can be empty.
- Each call gives exactly one line, even if `message` is empty.
- The message is written as it is, without prefixes or time.

```python
report("api slow")
report("auth down")
# stderr:
# api slow
# auth down
# stdout: пусто
```

## How to check

```sh
uv run pycourse start stderr-logging
uv run pycourse check stderr-logging
uv run pycourse hint stderr-logging
```

`start` creates `work/stderr-logging/solution.py` with a stub.
