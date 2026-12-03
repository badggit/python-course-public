# Entry points from pyproject.toml

This continues the mini-editor from the lesson about `pyproject.toml`: there you read the list
`tools`, and here you use the same technique to read the commands of the project.

## Task

In the file `solution.py`, write the function `read_entry_points(pyproject_text: str) -> dict[str, str]`.
It gets the text of `pyproject.toml`, parses it with the module `tomllib` and returns the table
`[project.scripts]` as a dictionary: the key is the command name, the value is the string
`"module:function"`, in the order of the file.

```python
text = """
[project]
name = "devkit"

[project.scripts]
devkit = "devkit.cli:main"
devkit-server = "devkit.server:main"
"""

read_entry_points(text)
# {'devkit': 'devkit.cli:main', 'devkit-server': 'devkit.server:main'}
read_entry_points('[project]\nname = "devkit"\n')
# {}
```

- A project without commands is a normal case: if there is no table `[project.scripts]` or even
  no `[project]`, the function returns an empty dictionary `{}`.
- The table can also be written as the line `scripts = { devkit = "devkit.cli:main" }` inside
  `[project]`: for `tomllib` it is the same table.
- Broken TOML is not a project without commands: do not catch the error `tomllib.TOMLDecodeError`.

## How to check

```sh
uv run pycourse start read-entry-points
uv run pycourse check read-entry-points
uv run pycourse hint read-entry-points
```

`start` creates `work/read-entry-points/solution.py` with a stub. A sample file for the tests lies
in `tests/data/pyproject.toml` of the exercise: it also has `[tool.devkit.server]`, which the
function does not read.
