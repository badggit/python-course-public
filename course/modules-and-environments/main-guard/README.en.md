# The `__main__` block

This continues the mini-editor from the lesson about `python -m`: the same `greeting`, but now the module
is run with a real command, and the tests check that importing the module prints nothing.

## Task

In the file `greet.py` write:

- the function `greeting(name: str) -> str` that returns the greeting `Hello, NAME!`;
- when run with the command `python -m greet NAME` from the exercise folder, the module prints `greeting(NAME)` as one
  line and exits with code 0.

```python
greeting("api")
# 'Hello, api!'
```

```sh
uv run pycourse start main-guard
cd work/main-guard
# write greet.py, then run it
uv run python -m greet api
```

```text
Hello, api!
```

Importing the module, for example `import greet` in a test or in a colleague's code, must print nothing. The command
runs when you run the module directly: both `python -m greet api` and `python greet.py api`.

## How to check

```sh
uv run pycourse start main-guard
uv run pycourse check main-guard
uv run pycourse hint main-guard
```

`start` creates `work/main-guard/greet.py` with a stub. The tests load `greet.py` and run
`python -m greet` and `python greet.py` as a separate process from the folder `work/main-guard/`.
