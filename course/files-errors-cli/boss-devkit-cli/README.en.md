# Boss: the devkit command line

The on-call scripts now call `devkit` themselves and decide by the exit code what to do next, so a
silent failure or an error in stdout breaks their whole chain.

This is the fifth step of the project `devkit`: the command gets subcommands on `argparse`, clear
errors in stderr and honest exit codes.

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
```

`logtools.py`, `devkit/__init__.py` and `devkit/logs.py` stay as in the previous step. The new
file `devkit/cli.py` contains:

- `class DevkitError(Exception)` - an error that the command line reports to the user;
- `read_log(path: str | Path) -> str` - reads the file in UTF-8 and returns its text. `OSError`
  (the file is missing, it is a folder, no permission) and `UnicodeDecodeError` (the bytes are not
  UTF-8) turn into `DevkitError` with the text `cannot read PATH: REASON`, where `PATH` is the path
  in the form in which it was passed, and `REASON` is the text of the original exception
  (`str(error)`). The new error is raised with `raise ... from error`, so the original one is in
  its `__cause__`;
- `main(argv: list[str] | None = None) -> int` - parses the arguments with `argparse` with
  `prog="devkit"` and `color=False` and returns the exit code. Since Python 3.14 `argparse` colors
  the usage and errors with ANSI codes if the environment asks for color, for example
  `PYTHON_COLORS=1`; the test sets `PYTHON_COLORS=1` and expects a message without color, and
  `color=False` turns color off even then. Subcommands inherit the `color` flag. `argv=None` means
  the arguments of the process (`sys.argv[1:]`). When called directly, `main` returns 0 on success
  and 1 on `DevkitError`, and an `argparse` argument error raises `SystemExit(2)` instead of
  returning 2.

`devkit/__main__.py` now only imports `main` from `devkit.cli` and hands its result to the
process: `if __name__ == "__main__": raise SystemExit(main())`. The function `main` of step 4
leaves this file. In your `__main__.py` both import forms work: `from devkit.cli import main`
and `from devkit.cli import main as main`. The scaffold uses the second, explicit form: it tells
the linter that the name is needed while there is no run block yet.

Subcommands (each one reads `FILE` with `read_log`):

- `levels FILE` - one line `LEVEL COUNT` for each level in the order `DEBUG`, `INFO`, `WARN`,
  `ERROR`, zero included (the output of step 4 does not change);
- `services FILE` - one line per service in alphabetical order of services:
  `SERVICE DEBUG=n INFO=n WARN=n ERROR=n`, where `n` is the number of entries of the level, zero
  included. The output has only services that have at least one entry; for a log without entries
  the output is empty;
- `top FILE --level LEVEL [--limit N]` - lines `SERVICE COUNT` from
  `top_services(text, LEVEL, N)`: by descending number of entries, on a tie by service name from A
  to Z, at most `N` lines. `--level` is required and accepts only `DEBUG`, `INFO`, `WARN`,
  `ERROR` (`choices`). `--limit` is an integer (`type=int`), 3 by default, and at least 1.
  Options can be written before and after `FILE`. If there are no entries of the level, the output
  is empty.

Each output line ends with a newline `\n`, fields are separated by one space.

An example for a log with two `INFO` entries, one `WARN` and five `ERROR`:

```sh
cd work/devkit
uv run --project ../.. python -m devkit services app.log
uv run --project ../.. python -m devkit top app.log --level ERROR --limit 2
```

```text
api DEBUG=0 INFO=1 WARN=0 ERROR=3
billing DEBUG=0 INFO=1 WARN=0 ERROR=1
worker DEBUG=0 INFO=0 WARN=1 ERROR=1
api 3
billing 1
```

`--project ../..` keeps the commands in the environment of the kit also after the last step of
the project, when `work/devkit/` gets its own `pyproject.toml`.

Exit codes and streams:

- Success: output in stdout, nothing in stderr, `main` returns 0.
- `DevkitError`: one line `devkit: MESSAGE` in stderr (for example,
  `devkit: cannot read app.log: [Errno 2] No such file or directory: 'app.log'`), nothing in
  stdout, no traceback, `main` returns 1. One line is promised for paths without newlines: a path
  with a CR or LF character gets into the message as is, such paths are out of scope.
- A usage error (no subcommand or `FILE`, another subcommand, an extra argument, a level not from
  the list, no `--level`, `--limit` not an integer or less than 1): an `argparse` message in stderr
  that starts with `usage: devkit`, nothing in stdout, exit code 2. The arguments are checked
  before the file is read: with a wrong level the code is 2 even if the file is missing.

The flags `--help` and `-h` are not part of the contract: `argparse` prints the help to stdout and
ends the process with code 0, and the check does not call them.

## How to check

```sh
uv run pycourse start boss-devkit-cli
uv run pycourse check boss-devkit-cli
uv run pycourse hint boss-devkit-cli
```

The tests run `python -m devkit` as a separate process from the folder `work/devkit/`, and call
`read_log` and `main` directly from `work/devkit/devkit/cli.py`; a sample log is in
`tests/data/service.log` of the exercise. The checks of the previous steps
`uv run pycourse check boss-log-levels`, `uv run pycourse check boss-log-summary`,
`uv run pycourse check boss-log-pipeline` and `uv run pycourse check boss-devkit-package` must
pass too.

## Moving on from the previous step

- Stays: `logtools.py` with six lines of re-export from `devkit.logs`, `devkit/__init__.py`
  (a docstring), `devkit/logs.py` with `LEVELS` and the functions
  `count_levels(text: str) -> dict[str, int]`,
  `parse_line(line: str) -> tuple[str, str, str, str] | None`,
  `summarize_by_service(text: str) -> dict[str, dict[str, int]]`,
  `iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]`,
  `filter_records(records: Iterable[tuple[str, str, str, str]], *, levels: Collection[str] | None = None, service: str | None = None) -> Iterator[tuple[str, str, str, str]]`
  and `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]`; the command
  `python -m devkit levels FILE` with the same output `LEVEL COUNT` and code 2 with the message
  `usage: devkit ...` in stderr on a usage error.
- New: the file `devkit/cli.py` with `class DevkitError(Exception)`,
  `read_log(path: str | Path) -> str` and `main(argv: list[str] | None = None) -> int`; the
  subcommands `services FILE` (lines `SERVICE DEBUG=n INFO=n WARN=n ERROR=n`) and
  `top FILE --level LEVEL [--limit N]` (lines `SERVICE COUNT`); a read error is the line
  `devkit: cannot read PATH: REASON` in stderr and code 1; `devkit/__main__.py` with
  `from devkit.cli import main as main` and `if __name__ == "__main__": raise SystemExit(main())`.
- Move your project into `work/devkit/` yourself; `pycourse start boss-devkit-cli --scaffold`
  gives a scaffold with stubs only and does not touch your files. `start` creates `devkit/cli.py`
  with stubs, but keeps your working `devkit/__main__.py` of step 4: replace its function `main`
  with an import from `devkit.cli` and a run block.
