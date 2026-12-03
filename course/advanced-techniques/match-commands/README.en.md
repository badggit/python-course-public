# Commands with match

This continues the mini-editor from the lesson about `match`: the same function `describe`, but
with more commands, and the kit tests check the order of the patterns.

## Task

In the file `solution.py` write `describe(command: list[str]) -> str`. A command is a list of
words, as after `split()`. Choose the answer with `match`:

- `[]` - `"empty command"`;
- `["status"]` - `"show status"`;
- `["restart", SERVICE]` - `"restart SERVICE"`;
- exactly three words `["deploy", SERVICE, "--force"]` - `"force deploy SERVICE"`;
- any other command `deploy` with at least `SERVICE` - `"deploy SERVICE"`: `["deploy", SERVICE]`
  and `deploy` with any words after `SERVICE`, except exactly one `--force`. For example,
  `["deploy", "api", "--force", "--dry-run"]` is `"deploy api"`;
- any other non-empty list - `"unknown command: NAME"`, where `NAME` is the first word. This also
  covers known words with a wrong number of arguments, for example `["status", "api"]` or
  `["restart"]`.

The order of the `case` blocks matters: a general pattern above a specific one shadows it.

The function does not change the list it gets.

```python
describe(["restart", "api"])
# 'restart api'
describe(["deploy", "api", "--force"])
# 'force deploy api'
describe(["deploy", "api", "--dry-run"])
# 'deploy api'
describe(["rollback", "api"])
# 'unknown command: rollback'
```

## How to check

```sh
uv run pycourse start match-commands
uv run pycourse check match-commands
uv run pycourse hint match-commands
```

`start` creates `work/match-commands/solution.py` with a stub.
