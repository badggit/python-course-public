# Boss: typed devkit

`devkit` has become a shared tool of the team, and any change can break someone else's script:
let pyright catch such errors before the on-call engineer does.

This is the seventh step of the project `devkit`: the report by services is described with the
types `Protocol` and `TypedDict`, and the report file passes the strict pyright check.

## Task

The structure of `work/devkit/` after this step:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    cli.py
    logs.py
    report.py
    repos.py
```

The files of steps 1-6 stay as they were. The new file `devkit/report.py` starts with the comment
line `# pyright: strict` (the first line of the file) and contains:

- `class LogSource(Protocol)` with the method `def read_text(self) -> str: ...` - anything that has
  such a method, for example `pathlib.Path` or your own class without inheritance. `read_text()`
  is called without arguments, so for `Path` the encoding is chosen by the interpreter: Python 3.15
  works in UTF-8 mode by default, and if you turn it off (`PYTHONUTF8=0`), `Path` is read in the
  locale encoding;
- `class ServiceReport(TypedDict)` with the fields in this order: `service: str`,
  `counts: dict[str, int]`, `total: int`;
- `build_report(source: LogSource) -> list[ServiceReport]` - reads the log text through
  `source.read_text()` (one call) and returns one report per service in alphabetical order of the
  services. Log entries are counted by the rules of the previous steps, as in
  `summarize_by_service`. `counts` always has the four keys `DEBUG`, `INFO`, `WARN`, `ERROR` in
  this order, zero included, the values are `int`; `total` is the sum of `counts` (`int`). Only
  services that have at least one entry get into the report; for a log without entries the result
  is an empty list;
- `worst_service(reports: Sequence[ServiceReport]) -> str | None` - the name of the service with
  the largest number of `ERROR` entries (`counts["ERROR"]`). On a tie the name that comes earlier
  in alphabetical order wins, whatever the order of the reports. If no report has `ERROR` entries
  (or the list is empty), the result is `None`. The input reports have all four keys in `counts`,
  as from `build_report`.

For example, for a log with `ERROR` entries for `api` (2), `billing` (2) and three `WARN` for
`cron`, `worst_service(build_report(source))` returns `"api"`.

Your own type check command from the folder `work/devkit/`:

```sh
cd work/devkit
uv run --project ../.. pyright devkit/report.py
```

It must finish with code 0 (`0 errors`). pyright runs from `work/devkit/`, so
`from devkit.logs import ...` in `report.py` is found. `--project ../..` takes the environment of
the kit (its root is two folders up): at the last step `work/devkit/` gets its own
`pyproject.toml`, and a plain `uv run` would create a new empty environment there without pyright.
pyright is in the dependencies of the kit; it needs Node.js on PATH (see Install in the kit
README): without the command `node` the test fails at once with the message
`Node.js is required for this boss`, and does not download Node.js itself. The test runs pyright with
`PYRIGHT_PYTHON_IGNORE_WARNINGS=1`, so that it does not go to PyPI to check for a new version, and
removes the other `PYRIGHT_PYTHON_*` variables from its environment: the test always takes pyright
from the kit and `node` from PATH. The test itself runs `python -P -m pyright`: the flag `-P` does
not put the start folder into `sys.path`, so a file `pyright.py` of yours in `work/devkit/` does not
replace pyright. The command `pyright` above does not look into this folder either.

Then the test copies all `.py` and `.pyi` files of the work folder keeping the structure
(`devkit/`, `logtools.py` and your helper modules; `tests/`, `__pycache__` and hidden folders like
`.venv` are not copied) to a temporary folder together with the file
`tests/data/typed_caller.py` of the exercise under a random name like `_pycourse_typed_caller_....py`,
so as not to overwrite your file with the same name (it also has `# pyright: strict`), and runs pyright there
on both files. This file imports `LogSource`, `ServiceReport`, `build_report` and
`worst_service`, passes an object of a source class that does not inherit from `LogSource` and puts the results into
variables of the declared types, for example `name: str | None = worst_service(reports)`. So
a too wide annotation like `-> object` passes the check of `report.py` itself, but not the test.
It also imports `Repo` from `devkit/repos.py` of step 6 and through `typing.assert_type` checks the types
of five fields: `name: str`, `language: str`, `stars: int`, `archived: bool` and
`topics: tuple[str, ...]`. The tests of step 6 check only the values at run time, and the field
annotations are checked by this step; pyright sees `devkit/repos.py` because it is in the copy.

## How to check

```sh
uv run pycourse start boss-typed-devkit
uv run pycourse check boss-typed-devkit
uv run pycourse hint boss-typed-devkit
```

The tests load `work/devkit/devkit/report.py`, call its functions with a `pathlib.Path` object and with
an object of their own source class and run pyright as a separate process from the folder `work/devkit/`; an
example log is in `tests/data/service.log` of the exercise. The checks of the previous steps
`uv run pycourse check boss-log-levels`, `uv run pycourse check boss-log-summary`,
`uv run pycourse check boss-log-pipeline`, `uv run pycourse check boss-devkit-package`,
`uv run pycourse check boss-devkit-cli` and `uv run pycourse check boss-repo-models` must pass
too.

## Moving on from the previous step

- Stays: `logtools.py` with six lines of re-export from `devkit.logs`, `devkit/__init__.py`
  (a docstring), `devkit/logs.py` with `LEVELS` and the functions of steps 1-3, including
  `summarize_by_service(text: str) -> dict[str, dict[str, int]]`; `devkit/cli.py` and
  `devkit/__main__.py` with the subcommands `levels`, `services` and `top`; `devkit/repos.py` with
  `Repo`, `load_repos` and `summarize_repos`. The step checks the exact annotations of the five
  fields of `Repo`: `name: str`, `language: str`, `stars: int`, `archived: bool` and
  `topics: tuple[str, ...]`.
- New: the file `devkit/report.py` with the first line `# pyright: strict`,
  `class LogSource(Protocol)` (`def read_text(self) -> str: ...`),
  `class ServiceReport(TypedDict)` (`service: str`, `counts: dict[str, int]`, `total: int`),
  `build_report(source: LogSource) -> list[ServiceReport]` and
  `worst_service(reports: Sequence[ServiceReport]) -> str | None`; the command
  `uv run --project ../.. pyright devkit/report.py` from `work/devkit/` finishes with code 0.
- Move your project into `work/devkit/` yourself; `pycourse start boss-typed-devkit --scaffold`
  gives a scaffold with stubs only and does not touch your files. `start` adds only the new
  `devkit/report.py` with stubs, the rest of your files stay as they are.
