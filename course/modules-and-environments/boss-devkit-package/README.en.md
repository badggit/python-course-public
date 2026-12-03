# Boss: the devkit package

Colleagues from the next shift want to count levels in their logs, but do not want to copy your file:
they need one command that runs from the project folder.

This is the fourth step of the `devkit` project: the set of functions from `logtools.py` becomes the package `devkit` with
the entry point `python -m devkit`.

## Task

The structure of `work/devkit/` after this step:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    logs.py
```

- `devkit/__init__.py` - only the module docstring. This file makes the folder `devkit/` a package.
- `devkit/logs.py` - the constant `LEVELS` and all functions of steps 1-3 with the same signatures and the same
  behavior, moved from `logtools.py`.
- `logtools.py` - a compatibility module that keeps only re-exports, one name per
  line, in the explicit form:

```python
from devkit.logs import count_levels as count_levels
from devkit.logs import filter_records as filter_records
from devkit.logs import iter_records as iter_records
from devkit.logs import parse_line as parse_line
from devkit.logs import summarize_by_service as summarize_by_service
from devkit.logs import top_services as top_services
```

  The form `import NAME as NAME` tells linters and pyright that the name is imported to pass it
  on, not forgotten.
- `devkit/__main__.py` - the function `main() -> None` that the block
  `if __name__ == "__main__": main()` at the end of the file calls.

The command `python -m devkit levels FILE` reads the file in UTF-8 and prints one line
`LEVEL COUNT` for each level in the order `DEBUG`, `INFO`, `WARN`, `ERROR`, then exits with
code 0. For example, for a log with two `INFO` entries, one `WARN` and five `ERROR`:

```sh
cd work/devkit
uv run --project ../.. python -m devkit levels app.log
```

```text
DEBUG 0
INFO 2
WARN 1
ERROR 5
```

`--project ../..` runs the command in the environment of the kit (its root is two folders above
`work/devkit/`). While `work/devkit/` has no `pyproject.toml` of its own, a plain `uv run` finds
the same environment, but at the last step of the project this file appears there, and a plain
`uv run` would create a new empty environment in `work/devkit/`.

Any other arguments (the argument FILE is missing, no arguments at all, another command, an extra argument)
print a usage message that starts with `usage: devkit` to stderr, print nothing
to stdout and exit the process with code 2. One line
`usage: devkit levels FILE` is enough: it is the format of `argparse`, which the command switches to in the next
step.

The flags `--help` and `-h` are not part of the contract: the check does not call them, and you can handle them
any way you like. In the next step `argparse` prints the help to stdout and exits the process with code 0.

Inside the package import the functions by the full path `from devkit.logs import count_levels`.
`python -m devkit` is run from `work/devkit/`: this folder goes to the start of `sys.path`, and the package
`devkit` is found by name.

## How to check

```sh
uv run pycourse start boss-devkit-package
uv run pycourse check boss-devkit-package
uv run pycourse hint boss-devkit-package
```

The tests run `python -m devkit` as a separate process from the folder `work/devkit/` and load
`work/devkit/logtools.py`; the sample log for them is in `tests/data/service.log` of the exercise.
The checks of the previous steps `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary` and `uv run pycourse check boss-log-pipeline` must also
pass: they still load `logtools.py`.

## Moving on from the previous step

- Stays: the file `logtools.py` with the same signatures and behavior, now as re-exports from
  `devkit.logs`:
  - `count_levels(text: str) -> dict[str, int]`;
  - `parse_line(line: str) -> tuple[str, str, str, str] | None`;
  - `summarize_by_service(text: str) -> dict[str, dict[str, int]]`;
  - `iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]`;
  - `filter_records(records: Iterable[tuple[str, str, str, str]], *, levels: Collection[str] | None = None, service: str | None = None) -> Iterator[tuple[str, str, str, str]]`;
  - `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]`.
- New: the package `devkit/` with the files `devkit/__init__.py` (a docstring),
  `devkit/logs.py` (`LEVELS = ("DEBUG", "INFO", "WARN", "ERROR")`, the import
  `from collections.abc import Collection, Iterable, Iterator` and the functions above),
  `devkit/__main__.py` with `main() -> None` and the command `python -m devkit levels FILE` that
  prints the lines `LEVEL COUNT` and exits with code 0; a usage error is the message
  `usage: devkit ...` on stderr and code 2.
- Move your project into `work/devkit/` yourself; `pycourse start boss-devkit-package --scaffold` gives
  a scaffold with stubs only and does not touch your files. `start` creates the new package files with
  stubs, but keeps your working `logtools.py`: move its functions into `devkit/logs.py` and
  replace them in `logtools.py` with re-export lines.
