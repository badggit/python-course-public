# Config errors

This continues the mini-editor from the lesson on custom exceptions: the same idea, but now the
port is read from a real file, and the file may be missing.

## Task

In the file `solution.py` declare the exception `class ConfigError(Exception)` and write the
function `read_port(path: str) -> int`. It reads a UTF-8 text config file and returns the number
from the first line of the form `port=NNNN`.

The config format:

```text
# Synthetic config of an invented service.
name=api
host=127.0.0.1
port=8080
```

- Lines end with `\n` or `\r\n`. Whitespace characters at both ends of a line do not matter: the
  line is first cleaned with `strip()`.
- The port is the first line that starts with `port=` after cleaning. Everything after `port=` is
  an integer. The other lines are not parsed.
- The file cannot be read (it is missing, it is a folder, no permission) or it is not UTF-8:
  `ConfigError`.
- There is no port line: `ConfigError`.
- After `port=` there is not an integer, for example `port=80a`: `ConfigError`.

Raise every `ConfigError` that grew out of someone else's error with `raise ConfigError(...) from
error`: the tests check that the original error is in `__cause__`. Do not catch `Exception` as a
whole and do not return 0 instead of an error: the script that calls `read_port` has to find out
that the config is bad.

```python
read_port("app.conf")  # the config shown above
# 8080
read_port("missing.conf")
# ConfigError, __cause__ is a FileNotFoundError
```

## How to check

```sh
uv run pycourse start config-errors
uv run pycourse check config-errors
uv run pycourse hint config-errors
```

`start` creates `work/config-errors/solution.py` with a stub. A sample config for the tests is in
`tests/data/service.txt` of the exercise.
