# Boss: retry and timing

The network connection drops now and then: a request fails, and a second later it goes through. The on-call
engineer wants `devkit` to retry such calls by itself and to show how long each operation took.

This is the tenth step of the project `devkit`: the module `devkit/helpers.py` with a retry
decorator and a context manager for measuring time. The name and the docstring of the wrapped
function must stay as they were.

## Task

The structure of `work/devkit/` after this step:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    aio.py
    api.py
    cli.py
    helpers.py
    logs.py
    report.py
    repos.py
```

The files of steps 1-9 stay as they were. The new file `devkit/helpers.py` contains:

- `def retry[**P, R](times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]` -
  a decorator factory: `@retry(3)` above `def` gives a function with the same arguments and the
  same result. The rules:
  - in total no more than `times` calls of the original function, each with the same arguments;
    the first successful call returns its result at once, there are no pauses between calls;
  - a retry happens only for exceptions from the tuple `exceptions`, as in `except exceptions:`:
    a subclass of a type from the tuple counts too. Any other exception propagates right after the
    call in which it appeared. The default value `(Exception,)` does not catch exceptions
    that do not inherit from `Exception`, for example `KeyboardInterrupt` and `SystemExit`;
  - if all `times` calls failed, the exception of the last call propagates, the same object,
    not a new one and not a wrapped one;
  - `times` less than 1 raises `ValueError` right in `retry(times)`, before the decorator
    gets the function;
  - the wrapper is made with `functools.wraps`: the result has the same `__name__` and `__doc__` as
    the original function, and `__wrapped__` is the original function itself;
- `@contextmanager def timed(label: str) -> Generator[None]` - a context manager for
  `with timed("load repos"):`. The value in `as` is `None`. When the block ends, `timed`
  writes to `sys.stderr` one line `LABEL took S.SSS s` with a newline at the end (one
  line is promised for a `label` without the characters CR and LF: such a character goes into the output as it is,
  for example `timed("one\ntwo")` gives two lines; such labels are outside the scope of this task): `LABEL` is
  `label`, `S.SSS` is the time of the block in seconds with three digits after the dot
  (`f"{seconds:.3f}"`), for example `load repos took 0.012 s`. The time is the difference of two calls
  `time.perf_counter()` (after `import time`, exactly through the module `time`): one on entering the
  block, the other on leaving it. Before the end of the block it writes nothing.
  The line is written also when the block raises an exception, and the exception itself propagates as
  it is: `timed` does not swallow it and does not replace it. To `sys.stdout` `timed` writes nothing: from step 12
  stdout is taken by the MCP protocol. The result type is `Generator[None]`, not `Iterator[None]`:
  pyright in strict mode treats `Iterator` on a function with `@contextmanager` as deprecated.

## How to check

```sh
uv run pycourse start boss-devkit-helpers
uv run pycourse check boss-devkit-helpers
uv run pycourse hint boss-devkit-helpers
```

The tests do not call `sleep`, and they check the exact duration only with fake clocks. One
check replaces `time.perf_counter` with a fake clock that shows `1.0` until the test switches it inside the `with` block, and `3.5`
after that. Inside the block the clock must have been read exactly once, and by the time the block exits, exactly twice in total, and
the test expects the line `load repos took 2.500 s`; so other clocks (`time.time()`, `time.monotonic()`) and
`from time import perf_counter` (a name taken before the replacement) do not pass this check. In the other
checks only the format of the `timed` line is checked: two format checks call `timed` with
the real `time.perf_counter()`, so the number of seconds there can be anything. The tests decorate
a fake function that fails with given exceptions and counts its calls, and they read
stdout and stderr through `capsys` from pytest.

The checks of the previous steps `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit`,
`uv run pycourse check boss-api-client` and `uv run pycourse check boss-async-fetch` must
pass too.

## Moving on from the previous step

- Stays: `logtools.py` with six lines of re-export from `devkit.logs`, `devkit/__init__.py`
  (a docstring), `devkit/logs.py`, `devkit/cli.py` and `devkit/__main__.py` with the subcommands
  `levels`, `services` and `top`; `devkit/repos.py` with `@dataclass(frozen=True) class Repo` and
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` and
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`; `devkit/report.py` with the first
  line `# pyright: strict`; `devkit/api.py` with `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` and
  `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`; `devkit/aio.py` with
  `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` and
  `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]`. The tests
  of this step do not call them, the tests of the previous steps check them.
- New: the file `devkit/helpers.py` with
  `def retry[**P, R](times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]`
  and `@contextmanager def timed(label: str) -> Generator[None]`. On leaving the block `with`,
  also by an exception, `timed` writes to stderr one line `LABEL took S.SSS s` and
  a newline.
- Move your project into `work/devkit/` yourself; `pycourse start boss-devkit-helpers --scaffold`
  gives a scaffold with stubs only and does not touch your files. `start` adds only the new
  `devkit/helpers.py` with stubs, the rest of your files stay as they are.
