# Boss: parallel loading

Polling the services one by one takes too long, and requesting all of them at once brings the API down.
Load them in parallel, but no more than a given number of requests at a time.

This is the ninth step of the project `devkit`: the module `devkit/aio.py` runs many calls of `fetch_json`
from step 8 with `asyncio`, keeps a limit on concurrent requests and stops the queue after the first
error.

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
    logs.py
    report.py
    repos.py
```

The files of steps 1-8 stay as they were. The new file `devkit/aio.py` does `import asyncio` and
`from devkit.api import ApiError, fetch_json` and contains:

- `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` -
  loads each address of `urls` with `fetch_json(url, timeout)` and returns the list of answers
  in the order of `urls`, not in the order they are ready. A repeated address is loaded once more: each
  element of `urls` is its own request and its own element of the result. Rules:
  - each request is made exactly like this: `await asyncio.to_thread(fetch_json, url, timeout)`.
    `fetch_json` blocks the thread, so it works in a pool thread, and the event loop is free.
    Both names are looked up at the moment of the call: `asyncio.to_thread` is an attribute of the module `asyncio`, and
    `fetch_json` is a global name of the module `devkit/aio.py`. The tests replace both, so do not write
    `from asyncio import to_thread`, do not save the functions in advance in a default argument or a
    closure, and do not go to a thread in another way (`loop.run_in_executor`).
    There must be no blocking calls inside coroutines (`time.sleep`, `threading.Semaphore`
    with `acquire()`, a direct call of `fetch_json`): such a call stops the whole event loop:
    the other tasks stand still, and the `asyncio` timeouts do not fire on time. One of the ways to limit the number of
    concurrent requests is `asyncio.Semaphore(limit)`;
  - no more than `limit` requests run at the same time;
  - the requests start in the order of `urls`: when a slot becomes free, it goes to the next address of the
    list that has not started yet, and that address at once does `await asyncio.to_thread(...)`. The start
    is the entry into the body of the coroutine `asyncio.to_thread` in the event loop, when it is awaited with `await`.
    The call `asyncio.to_thread(...)` itself only creates a coroutine object and starts nothing; in
    JS a call of an async function runs its body at once up to the first `await`. In what order the threads
    then reach the server is decided by the thread scheduler, and this is not checked;
  - the first error is the first `ApiError` that came to the event loop from
    `asyncio.to_thread` (the first by the time of its return to the loop, not by its place in `urls` and not by
    the order of events inside the threads). `fetch_all` raises it as it is:
    the same object (and of the same class, if it is a subclass of `ApiError`), not a new one, not wrapped
    and not inside an `ExceptionGroup`. Its
    `__cause__` and `__context__` stay as `fetch_json` set them: for a 404 answer
    `__context__` is `urllib.error.HTTPError` (`__cause__` is `None`, because `fetch_json`
    uses `raise ... from None`), and for a refusal by the address scheme (`file:` or `ftp:`) both are `None`.
    One exception: if you raise this error right inside `except*`, Python writes the group itself
    into its `__context__`, and the `HTTPError` is gone from there. The tests accept this, because
    the traceback stays clean thanks to `from None`, but it is better to remember the error and raise it
    after the whole `try`.
    After the first error no request from the queue starts any more. Requests already running in
    threads are not interrupted (the cancellation of the coroutine that awaits `asyncio.to_thread` does not
    stop the thread itself) and finish by themselves or fail on their `timeout`;
  - a `limit` less than 1 raises `ValueError` before any request, also for an empty list
    `urls`;
  - `timeout` is not a deadline for the whole request, but a limit for each blocking action with the socket
    (the connection, each read), as in step 8. A server that sends the body in parts with pauses
    shorter than `timeout` can stretch the request longer than `timeout`;
- `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` - a plain
  function (not `async def`) for synchronous code: it returns
  `asyncio.run(fetch_all(urls, limit=limit, timeout=timeout))`, that is, it passes the arguments to
  `fetch_all` of the module and returns its list as it is (the tests replace `fetch_all`, so
  do not repeat its work here with your own loop over `fetch_json`). Each call creates its own event
  loop, so you cannot call it from inside a loop that is already running: `asyncio.run` then raises
  `RuntimeError`.

## How to check

```sh
uv run pycourse start boss-async-fetch
uv run pycourse check boss-async-fetch
uv run pycourse hint boss-async-fetch
```

The tests check the order of the starts and the number of concurrent calls. Time limits are needed
only to catch a hang. Some checks go through the real `fetch_json` to a
local server `http.server` on `127.0.0.1` with a free port; during the tests `no_proxy`
and `NO_PROXY` are `*`. The server counts the requests that are in progress right now and answers on the paths:

| Path | Status | Content-Type | Body |
|------|--------|--------------|------|
| `/item/N` | 200 | `application/json` | `{"item": N}` |
| `/missing` | 404 | `application/json` | `{"error": "not found"}` |
| `/null` | 200 | `application/json` | `null` |
| `/false` | 200 | `application/json` | `false` |
| `/zero` | 200 | `application/json` | `0` |

In the error check the server holds each `/item/N` until it gives the 404 answer for `/missing`, and
then answers `/item/N` with code 404 too. Other checks replace `aio.fetch_json`
with a fake function that waits for a signal of the test, and wrap `asyncio.to_thread`: the wrapper
records the address of each start and counts the calls that have not finished yet. This way the test sees
the order of the starts and the number of requests in progress without a race on time.

The checks of the previous steps `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit` and
`uv run pycourse check boss-api-client` must pass too.

## Moving on from the previous step

- Stays: `logtools.py` with six lines of re-export from `devkit.logs`, `devkit/__init__.py`
  (a docstring), `devkit/logs.py`, `devkit/cli.py` and `devkit/__main__.py` with the subcommands
  `levels`, `services` and `top`; `devkit/repos.py` with `@dataclass(frozen=True) class Repo` and
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` and
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`; `devkit/report.py` with the first
  line `# pyright: strict`; `devkit/api.py` with `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` (the tests of this step call it through
  `fetch_all` and `fetch_all_sync` and expect `ApiError` with `urllib.error.HTTPError` in `__context__`
  for a 404 answer or the group of `except*`, as said above, and also replace it with a function that raises a ready `ApiError` object) and `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`.
- New: the file `devkit/aio.py` with `import asyncio`,
  `from devkit.api import ApiError, fetch_json`,
  `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` and
  `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]`.
- Move your project into `work/devkit/` yourself; `pycourse start boss-async-fetch --scaffold` gives
  a scaffold with stubs only and does not touch your files. `start` adds only the new
  `devkit/aio.py` with stubs, the rest of your files stay as they are.
