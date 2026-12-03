import asyncio
import importlib
import inspect
import signal
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Awaitable, Callable, Generator, Sequence
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import FrameType, ModuleType
from typing import cast

import pytest
from pckit.testing import work_dir

HOLD_SECONDS = 10.0
IDLE_SECONDS = 12.0
START_GUARD_SECONDS = 5.0
SYNC_GUARD_SECONDS = 10.0
FINISH_SECONDS = 10.0
GRACE_SECONDS = 1.0
POLL_SECONDS = 0.01
WATCHDOG_SECONDS = 30.0
WATCHDOG_REPEAT_SECONDS = 1.0


# A module counts as learner code when it is devkit or its file lies in the work folder
# (a top-level helper of the learner, for example), outside tests/.
def is_work_module(module: ModuleType | None, key: str, folder: Path) -> bool:
    if key.split(".")[0] == "devkit":
        return True
    file = getattr(module, "__file__", None)
    if not isinstance(file, str):
        return False
    path = Path(file).resolve()
    return path.is_relative_to(folder) and not path.is_relative_to(folder / "tests")


# The module is imported as devkit.NAME, the way the package runs, so relative imports
# such as "from .logs import ..." work. Every learner module is dropped first, so each
# call gets fresh work folder code, not a stale copy in a helper.
def load_devkit_module(name: str) -> ModuleType:
    folder = work_dir().resolve()
    if sys.path[:1] != [str(folder)]:
        sys.path.insert(0, str(folder))
    stale = [
        key
        for key, module in list(sys.modules.items())
        if is_work_module(module, key, folder)
    ]
    for key in stale:
        del sys.modules[key]
    importlib.invalidate_caches()
    module = importlib.import_module(f"devkit.{name}")
    expected = folder / "devkit" / f"{name}.py"
    assert Path(str(module.__file__)).resolve() == expected, module.__file__
    return module


def load_aio_module() -> ModuleType:
    return load_devkit_module("aio")


# aio.py imports ApiError from devkit.api, so this is the class it raises.
def api_error_class() -> type[Exception]:
    error_class: type[Exception] = importlib.import_module("devkit.api").ApiError
    return error_class


# Walks __context__ and the members of exception groups, each object once: an ApiError
# raised again inside except* gets the group that holds it as __context__, a cycle.
def context_chain(error: BaseException) -> list[BaseException]:
    seen: set[int] = set()
    chain: list[BaseException] = []
    pending: list[BaseException | None] = [error.__context__]
    while pending:
        current = pending.pop()
        if current is None or id(current) in seen:
            continue
        seen.add(id(current))
        chain.append(current)
        pending.append(current.__context__)
        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)
    return chain


# The errors traceback prints as chained, by the same rule it uses: __cause__ first,
# else a __context__ that from None does not hide; members of a group are walked too.
def shown_chained(error: BaseException) -> list[BaseException]:
    shown: list[BaseException] = []
    seen: set[int] = set()
    pending = [error]
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        linked = current.__cause__
        if linked is None and not current.__suppress_context__:
            linked = current.__context__
        if linked is not None:
            shown.append(linked)
            pending.append(linked)
        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)
    return shown


# fetch_json raises the ApiError of a 404 from None with its HTTPError in __context__.
# Raising that object again inside except* makes Python replace __context__ with the
# group that holds it, so the HTTPError is gone there; from None still keeps the
# traceback clean, and both shapes pass.
def check_404_error_chain(error: BaseException) -> None:
    assert error.__cause__ is None, error.__cause__
    assert error.__suppress_context__, (
        "the ApiError of fetch_json is raised from None, and fetch_all keeps it so"
    )
    chain = context_chain(error)
    kept = any(isinstance(item, urllib.error.HTTPError) for item in chain)
    reraised = any(item is error for item in chain)
    assert kept or reraised, (
        "the ApiError of a 404 must keep its urllib.error.HTTPError in __context__ "
        f"(or come from a raise inside except*), got {error.__context__!r}"
    )
    # Only the ApiError is printed: no chained error and no group.
    assert not isinstance(error, BaseExceptionGroup), (
        "fetch_all raises the ApiError itself, not a group that holds it"
    )
    assert shown_chained(error) == [], (
        "the ApiError of fetch_json is raised from None, and fetch_all keeps it so"
    )


class CountingServer(ThreadingHTTPServer):
    daemon_threads = True
    condition: threading.Condition
    started: int
    hits: dict[int, int]
    active: int
    released: bool
    hold_timed_out: bool
    # In the error test the /missing handler releases the hold, and a held /item/N
    # answers 404 too.
    error_mode: bool


class CountingHandler(BaseHTTPRequestHandler):
    @property
    def counting(self) -> CountingServer:
        return cast(CountingServer, self.server)

    def answer(self, status: int, body: bytes) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except BrokenPipeError, ConnectionResetError:
            # A client that gave up has closed its socket already.
            pass

    def do_GET(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        if path == "/missing":
            self.answer(404, b'{"error": "not found"}')
            if self.counting.error_mode:
                # The whole 404 is written: the held requests may go on. Nothing here
                # waits for the client.
                with self.counting.condition:
                    self.counting.released = True
                    self.counting.condition.notify_all()
        elif path == "/null":
            self.answer(200, b"null")
        elif path == "/false":
            self.answer(200, b"false")
        elif path == "/zero":
            self.answer(200, b"0")
        elif path.startswith("/item/") and path.removeprefix("/item/").isdigit():
            self.item(int(path.removeprefix("/item/")))
        else:
            self.answer(404, b'{"error": "unknown path"}')

    def item(self, number: int) -> None:
        server = self.counting
        with server.condition:
            server.started += 1
            server.hits[number] = server.hits.get(number, 0) + 1
            server.active += 1
            server.condition.notify_all()
            # Only the sticky flag is read: a request that leaves cannot put the
            # others back on hold.
            if not server.condition.wait_for(
                lambda: server.released, timeout=HOLD_SECONDS
            ):
                server.hold_timed_out = True
            server.active -= 1
            server.condition.notify_all()
        if server.error_mode:
            self.answer(404, b'{"error": "not found"}')
        else:
            self.answer(200, f'{{"item": {number}}}'.encode())

    def log_message(self, format: str, *args: object) -> None:
        pass


@contextmanager
def counting_server(*, error_mode: bool) -> Generator[CountingServer]:
    server = CountingServer(("127.0.0.1", 0), CountingHandler)
    server.condition = threading.Condition()
    server.started = 0
    server.hits = {}
    server.active = 0
    server.released = not error_mode
    server.hold_timed_out = False
    server.error_mode = error_mode
    thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def base_url(server: CountingServer) -> str:
    return f"http://127.0.0.1:{server.server_address[1]}"


def watchdog_fired(signum: int, frame: FrameType | None) -> None:
    pytest.fail(
        f"the test did not finish within {WATCHDOG_SECONDS:.0f} s; a common cause is a "
        "blocked event loop: a blocking call inside a coroutine (threading.Semaphore."
        "acquire, time.sleep, a direct fetch_json call) stops every other task and "
        "every asyncio timeout too"
    )


# The asyncio guards of these tests run on the event loop, so a solution that blocks
# the loop freezes them too. SIGALRM comes from the OS timer instead: its handler runs
# in the main thread even while it waits in a blocking call and fails the test with a
# traceback. It repeats every second, so cleanup code that blocks again is interrupted
# too. Without setitimer (Windows) only the time limit of pycourse check is left.
@pytest.fixture(autouse=True)
def hard_watchdog() -> Generator[None]:
    if not hasattr(signal, "setitimer"):
        yield
        return
    previous = signal.signal(signal.SIGALRM, watchdog_fired)
    signal.setitimer(signal.ITIMER_REAL, WATCHDOG_SECONDS, WATCHDOG_REPEAT_SECONDS)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


# A proxy from the environment of the learner must not take any request.
@pytest.fixture(autouse=True)
def no_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.setenv(name, "*")
    # urlopen keeps its global opener with the proxy settings read when it was built.
    monkeypatch.setattr(urllib.request, "_opener", None)


# Records each start in the event loop: the wrapper is async def, so its body runs when
# the coroutine from asyncio.to_thread(...) is awaited, not when it is created. Start
# order is the order of these entries, not the order in which worker threads reach
# fetch_json or the server. It also counts calls in flight inside the wrapper: with
# limit=2 a third call that enters while two are still running breaks the limit.
class StartRecorder:
    def __init__(self) -> None:
        self.original = asyncio.to_thread
        self.urls: list[object] = []
        self.funcs: list[object] = []
        self.in_flight = 0
        self.peak = 0
        # Set on every call, so a test can wait for a number of starts without timing.
        self.changed = asyncio.Event()

    async def to_thread(
        self, func: Callable[..., object], /, *args: object, **kwargs: object
    ) -> object:
        self.urls.append(args[0] if args else None)
        self.funcs.append(func)
        self.changed.set()
        self.in_flight += 1
        self.peak = max(self.peak, self.in_flight)
        try:
            return await self.original(func, *args, **kwargs)
        finally:
            self.in_flight -= 1

    # The function itself must go to the thread: a lambda or wrapper around fetch_json
    # hides it from the patch point.
    def check_funcs(self, aio: ModuleType) -> None:
        wrong = [func for func in self.funcs if func is not aio.fetch_json]
        assert not wrong, (
            "every request must be asyncio.to_thread(fetch_json, url, timeout) with "
            f"the function fetch_json itself, not a wrapper; got {wrong[0]!r}"
        )

    async def wait_starts(self, count: int) -> None:
        while len(self.urls) < count:
            self.changed.clear()
            await self.changed.wait()


def record_starts(monkeypatch: pytest.MonkeyPatch, aio: ModuleType) -> StartRecorder:
    # asyncio.to_thread is a patch point, so aio.py must reach it through the module.
    assert getattr(aio, "asyncio", None) is asyncio, (
        "devkit/aio.py must do import asyncio and call asyncio.to_thread"
    )
    recorder = StartRecorder()
    monkeypatch.setattr(asyncio, "to_thread", recorder.to_thread)
    return recorder


STUCK_MESSAGE = (
    f"did not finish within {FINISH_SECONDS:.0f} s although every request could end; "
    "a common cause is a semaphore slot that is not released after a request "
    "or a blocked event loop"
)


# Every wait for fetch_all in these tests is bounded: a solution that leaks a semaphore
# slot (acquire without release) leaves the queued URLs waiting forever. Only the
# expiry of this guard is reported as stuck; a TimeoutError from fetch_all goes out.
async def bounded[T](awaitable: Awaitable[T]) -> T:
    guard = asyncio.timeout(FINISH_SECONDS)
    try:
        async with guard:
            return await awaitable
    except TimeoutError:
        if not guard.expired():
            raise
        pytest.fail(f"fetch_all {STUCK_MESSAGE}")


def run_fetch_all(
    aio: ModuleType, urls: Sequence[str], *, limit: int, timeout: float
) -> list[object]:
    fetch_all = cast(Callable[..., Awaitable[list[object]]], aio.fetch_all)
    return asyncio.run(bounded(fetch_all(urls, limit=limit, timeout=timeout)))


# fetch_all_sync runs its own loop, so the guard is a daemon thread: a stuck call is
# reported and left behind instead of hanging the run.
def call_bounded[T](call: Callable[[], T]) -> T:
    results: list[T] = []
    errors: list[BaseException] = []

    def target() -> None:
        try:
            results.append(call())
        except BaseException as error:
            errors.append(error)

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(timeout=FINISH_SECONDS)
    if thread.is_alive():
        pytest.fail(f"fetch_all_sync {STUCK_MESSAGE}")
    if errors:
        raise errors[0]
    return results[0]


def test_fetch_all_keeps_order(monkeypatch: pytest.MonkeyPatch) -> None:
    aio = load_aio_module()
    assert inspect.iscoroutinefunction(aio.fetch_all), "fetch_all must be async def"
    # Part 1: the real fetch_json over HTTP, no hold. URL 1 is listed twice: every
    # item of urls is its own request, there is no dedup.
    numbers = [0, 1, 2, 1, 3]
    with counting_server(error_mode=False) as server:
        base = base_url(server)
        urls = [f"{base}/item/{number}" for number in numbers]
        result = run_fetch_all(aio, urls, limit=2, timeout=5.0)
    assert result == [{"item": number} for number in numbers]
    assert server.hits == {0: 1, 1: 2, 2: 1, 3: 1}, (
        f"requests per item: {server.hits}; a repeated URL must be fetched again"
    )
    # Falsy JSON answers (null, false, 0) are results too and keep their places.
    with counting_server(error_mode=False) as server:
        base = base_url(server)
        # urls is a Sequence: a tuple must work as well as a list.
        url_tuple = tuple(
            f"{base}/{path}" for path in ("item/0", "null", "false", "zero", "item/2")
        )
        result = run_fetch_all(aio, url_tuple, limit=2, timeout=5.0)
    assert isinstance(result, list), f"fetch_all must return a list, got {type(result)}"
    # False == 0 in Python, so the falsy answers are checked by identity and type.
    assert (
        len(result) == 5
        and result[1] is None
        and result[2] is False
        and type(result[3]) is int
        and result[3] == 0
    ), f"the answers null, false and 0 must stay in place as None, False, 0: {result}"
    assert result == [{"item": 0}, None, False, 0, {"item": 2}], result
    # Part 2: URL 0 is held until URL 2 runs, and URL 2 can start only in the slot
    # that URL 1 frees, so URL 1 finishes first whatever the thread scheduling.
    urls = ["http://127.0.0.1:9/a", "http://127.0.0.1:9/b", "http://127.0.0.1:9/c"]
    event = threading.Event()
    timed_out: list[bool] = []
    timeouts: list[float] = []

    def fake_fetch_json(url: str, timeout: float) -> object:
        timeouts.append(timeout)
        if url == urls[0] and not event.wait(timeout=START_GUARD_SECONDS):
            timed_out.append(True)
        if url == urls[2]:
            event.set()
        return {"url": url}

    monkeypatch.setattr(aio, "fetch_json", fake_fetch_json)
    starts = record_starts(monkeypatch, aio)
    result = run_fetch_all(aio, urls, limit=2, timeout=2.5)
    assert not timed_out, (
        "URL 2 did not start after URL 1 finished: a free slot must go to the next URL"
    )
    starts.check_funcs(aio)
    assert starts.urls == urls
    assert result == [{"url": url} for url in urls]
    assert timeouts == [2.5] * 3


def test_fetch_all_respects_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    aio = load_aio_module()
    urls = [f"http://127.0.0.1:9/item/{number}" for number in range(4)]
    lock = threading.Lock()
    event = threading.Event()
    counts = {"in_flight": 0, "peak": 0}

    # Every call blocks until the test lets them all go, so calls in flight pile up.
    def fake_fetch_json(url: str, timeout: float) -> object:
        with lock:
            counts["in_flight"] += 1
            counts["peak"] = max(counts["peak"], counts["in_flight"])
        event.wait(timeout=HOLD_SECONDS)
        with lock:
            counts["in_flight"] -= 1
        return {"url": url}

    def in_flight() -> int:
        with lock:
            return counts["in_flight"]

    monkeypatch.setattr(aio, "fetch_json", fake_fetch_json)
    starts = record_starts(monkeypatch, aio)

    async def scenario() -> tuple[list[object], bool]:
        task = asyncio.create_task(aio.fetch_all(urls, limit=2, timeout=5.0))
        loop = asyncio.get_running_loop()
        reached_two = False
        try:
            deadline = loop.time() + START_GUARD_SECONDS
            while not task.done() and loop.time() < deadline:
                if in_flight() >= 2:
                    reached_two = True
                    break
                await asyncio.sleep(POLL_SECONDS)
            # A solution without a limit gets a third call in within the grace.
            deadline = loop.time() + GRACE_SECONDS
            while reached_two and not task.done() and loop.time() < deadline:
                if in_flight() >= 3 or starts.peak > 2:
                    break
                await asyncio.sleep(POLL_SECONDS)
        finally:
            event.set()
        return await bounded(task), reached_two

    result, reached_two = asyncio.run(scenario())
    assert reached_two, "fetch_all never ran 2 requests at once with limit=2"
    assert starts.peak <= 2, (
        f"{starts.peak} calls of asyncio.to_thread were in flight at once with limit=2"
    )
    assert counts["peak"] <= 2, (
        f"{counts['peak']} requests were in flight at once with limit=2"
    )
    starts.check_funcs(aio)
    assert starts.urls == urls
    assert result == [{"url": url} for url in urls]
    check_held_limit(monkeypatch, aio, limit=1)
    check_held_limit(monkeypatch, aio, limit=3)


# The first `limit` calls are held. limit=1 catches a client that ignores limit (a
# constant Semaphore(2), for example): no second call may enter asyncio.to_thread while
# the first is held. limit=3 catches one that caps it (Semaphore(min(limit, 2))): all
# three held calls must start.
def check_held_limit(
    monkeypatch: pytest.MonkeyPatch, aio: ModuleType, *, limit: int
) -> None:
    urls = [f"http://127.0.0.1:9/held/{number}" for number in range(limit + 2)]
    release = threading.Event()

    def fake_fetch_json(url: str, timeout: float) -> object:
        if url in urls[:limit]:
            release.wait(timeout=HOLD_SECONDS)
        return {"url": url}

    monkeypatch.setattr(aio, "fetch_json", fake_fetch_json)
    starts = record_starts(monkeypatch, aio)

    async def scenario() -> tuple[list[object], list[object]]:
        task = asyncio.create_task(aio.fetch_all(urls, limit=limit, timeout=5.0))
        try:
            try:
                async with asyncio.timeout(START_GUARD_SECONDS):
                    await starts.wait_starts(limit)
            except TimeoutError:
                pytest.fail(
                    f"with limit={limit} only {len(starts.urls)} requests started "
                    f"within {START_GUARD_SECONDS} s: {limit} must run at once"
                )
            # A few more loop steps let a client that ignores limit start its next call.
            for _ in range(10):
                await asyncio.sleep(0)
            held = list(starts.urls)
        finally:
            release.set()
        return await bounded(task), held

    result, held = asyncio.run(scenario())
    assert held == urls[:limit], (
        f"with limit={limit} and the first {limit} requests still running, the calls "
        f"{held} had started: the next request must wait for a free slot"
    )
    assert starts.peak == limit, (
        f"{starts.peak} calls of asyncio.to_thread were in flight at once "
        f"with limit={limit}"
    )
    starts.check_funcs(aio)
    assert starts.urls == urls
    assert result == [{"url": url} for url in urls]


def test_fetch_all_raises_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    aio = load_aio_module()
    api_error = api_error_class()
    starts = record_starts(monkeypatch, aio)
    with counting_server(error_mode=True) as server:
        base = base_url(server)
        urls = [f"{base}/missing"] + [f"{base}/item/{number}" for number in range(5)]

        async def scenario() -> BaseException:
            with pytest.raises(api_error) as info:
                await bounded(aio.fetch_all(urls, limit=2, timeout=5.0))
            # Queued tasks left running after the error get their chance to start a
            # request before the verdict.
            others = asyncio.all_tasks() - {asyncio.current_task()}
            if others:
                _, pending = await asyncio.wait(others, timeout=IDLE_SECONDS)
                assert not pending, "background tasks did not finish"
            return info.value

        # asyncio.run also waits for the threads of the default executor.
        error = asyncio.run(scenario())
        with server.condition:
            server.condition.wait_for(lambda: server.active == 0, timeout=IDLE_SECONDS)
            assert not server.hold_timed_out, "server hold timed out"
    check_404_error_chain(error)
    # /missing and /item/0 take the 2 slots, and every request here ends with a 404,
    # so a slot is free only after an error. A client that keeps the queue going (no
    # limit, or gather with return_exceptions=True) starts all six requests: /missing
    # and the five /item/N.
    assert starts.urls[:1] == [urls[0]], starts.urls
    late = [url for url in starts.urls if url not in urls[:2]]
    assert not late, (
        "with limit=2 both slots are busy and every request answers 404, so only the "
        f"first two URLs may start; these requests started too: {late}"
    )

    # The very object raised by fetch_json comes out, a subclass instance too, with its
    # __cause__ as it is: None here, like the scheme refusal of fetch_json.
    class GoneError(api_error):
        pass

    original = GoneError("GET http://127.0.0.1:9/gone failed with HTTP 410")

    def failing_fetch_json(url: str, timeout: float) -> object:
        raise original

    monkeypatch.setattr(aio, "fetch_json", failing_fetch_json)
    with pytest.raises(api_error) as info:
        run_fetch_all(aio, ["http://127.0.0.1:9/gone"], limit=1, timeout=1.0)
    assert info.value is original, repr(info.value)
    assert info.value.__cause__ is None, info.value.__cause__

    # Two failures in a fixed order: the slow URL is first in the list, but its fake
    # fails only after the error of the fast URL has come back to the event loop
    # through asyncio.to_thread. The first failure in time wins. The wait has a guard
    # only to report a client that never runs the two requests at once.
    slow_url, fast_url = "http://127.0.0.1:9/slow-fail", "http://127.0.0.1:9/fast-fail"
    slow_error = api_error(f"GET {slow_url} failed with HTTP 503")
    fast_error = api_error(f"GET {fast_url} failed with HTTP 500")
    fast_seen = threading.Event()
    slow_timed_out: list[bool] = []
    inner_to_thread = asyncio.to_thread

    def two_failures(url: str, timeout: float) -> object:
        if url == slow_url:
            if not fast_seen.wait(timeout=HOLD_SECONDS):
                slow_timed_out.append(True)
            raise slow_error
        raise fast_error

    async def observing_to_thread(
        func: Callable[..., object], /, *args: object, **kwargs: object
    ) -> object:
        try:
            return await inner_to_thread(func, *args, **kwargs)
        except BaseException:
            if args and args[0] == fast_url:
                fast_seen.set()
            raise

    monkeypatch.setattr(aio, "fetch_json", two_failures)
    monkeypatch.setattr(asyncio, "to_thread", observing_to_thread)
    with pytest.raises(api_error) as info:
        run_fetch_all(aio, [slow_url, fast_url], limit=2, timeout=1.0)
    assert not slow_timed_out, (
        "with limit=2 the second URL must run while the first one is still running"
    )
    assert info.value is fast_error, (
        f"the first failure in time must come out, got {info.value!r}"
    )


# The sync check runs in a child process: a fetch_all_sync that waits on its own
# Semaphore(0) blocks inside asyncio.run, and only a process timeout can stop it.
SYNC_BAD_LIMIT_RUNNER = """
import sys

sys.path.insert(0, sys.argv[1])
from devkit import aio

url = sys.argv[2]
for limit in (0, -1):
    try:
        aio.fetch_all_sync([url], limit=limit, timeout=5.0)
    except ValueError:
        continue
    print(f"fetch_all_sync(limit={limit}) returned without ValueError")
    sys.exit(1)
# An empty list is no excuse: the limit is checked before anything else.
try:
    aio.fetch_all_sync([], limit=0, timeout=5.0)
except ValueError:
    pass
else:
    print("fetch_all_sync([], limit=0) returned without ValueError")
    sys.exit(1)
"""


def check_sync_rejects_bad_limit(url: str) -> None:
    folder = work_dir().resolve()
    try:
        done = subprocess.run(
            [sys.executable, "-c", SYNC_BAD_LIMIT_RUNNER, str(folder), url],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=SYNC_GUARD_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        pytest.fail(
            f"fetch_all_sync(limit=0) did not finish in {SYNC_GUARD_SECONDS:.0f} s; "
            "ValueError was expected before the first request"
        )
    assert done.returncode == 0, (
        "fetch_all_sync must raise ValueError for limit < 1 before the first request:\n"
        f"{done.stdout}{done.stderr}"
    )


def test_fetch_all_rejects_bad_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    aio = load_aio_module()
    starts = record_starts(monkeypatch, aio)

    # Semaphore(0) would wait forever, so the call has a guard.
    async def guarded(urls: list[str], limit: int) -> object:
        async with asyncio.timeout(START_GUARD_SECONDS):
            return await aio.fetch_all(urls, limit=limit, timeout=5.0)

    with counting_server(error_mode=False) as server:
        urls = [f"{base_url(server)}/item/0"]
        for limit in (0, -1):
            with pytest.raises(ValueError):
                asyncio.run(guarded(urls, limit))
            with pytest.raises(ValueError):
                asyncio.run(guarded([], limit))
        check_sync_rejects_bad_limit(urls[0])
        assert server.started == 0
    assert starts.urls == []
    assert asyncio.run(guarded([], 2)) == []


# Part 1 runs in a child process for the same reason as the bad limit check: a
# fetch_all_sync that waits forever must fail the test, not hang the run. The child
# replaces fetch_all with a recorder and fetch_json with a trap, makes two calls and
# checks the arguments, the returned object and the two closed event loops.
SYNC_DELEGATES_RUNNER = """
import asyncio
import sys

sys.path.insert(0, sys.argv[1])
from devkit import aio

calls = []
loops = []
sentinels = []


async def fake_fetch_all(urls, *, limit, timeout):
    calls.append((list(urls), limit, timeout))
    loops.append(asyncio.get_running_loop())
    sentinel = [object()]
    sentinels.append(sentinel)
    return sentinel


def no_fetch_json(url, timeout):
    raise AssertionError(
        f"fetch_all_sync called fetch_json({url!r}, {timeout}) itself; "
        "it must run fetch_all with asyncio.run"
    )


aio.fetch_all = fake_fetch_all
aio.fetch_json = no_fetch_json
first = aio.fetch_all_sync(["http://127.0.0.1:9/a"], limit=2, timeout=1.5)
second = aio.fetch_all_sync(["http://127.0.0.1:9/b"], limit=1, timeout=0.5)
# Explicit raises, not assert: PYTHONOPTIMIZE strips assert statements.
expected = [
    (["http://127.0.0.1:9/a"], 2, 1.5),
    (["http://127.0.0.1:9/b"], 1, 0.5),
]
if calls != expected:
    raise AssertionError(
        f"fetch_all_sync must call fetch_all(urls, limit=..., timeout=...): {calls}"
    )
if first is not sentinels[0] or second is not sentinels[1]:
    raise AssertionError("fetch_all_sync must return the list from fetch_all as is")
if loops[0] is loops[1]:
    raise AssertionError("each call must run its own event loop")
if not all(loop.is_closed() for loop in loops):
    raise AssertionError(
        "the event loop must be closed when fetch_all_sync returns (asyncio.run)"
    )
"""


def check_sync_delegates() -> None:
    folder = work_dir().resolve()
    try:
        done = subprocess.run(
            [sys.executable, "-c", SYNC_DELEGATES_RUNNER, str(folder)],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=SYNC_GUARD_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        pytest.fail(
            f"fetch_all_sync did not return within {SYNC_GUARD_SECONDS:.0f} s with a "
            "fetch_all that returns at once; it must return asyncio.run(fetch_all(...))"
        )
    assert done.returncode == 0, (
        "fetch_all_sync must hand its arguments to fetch_all:\n"
        f"{done.stdout}{done.stderr}"
    )


def test_fetch_all_sync_runs_loop() -> None:
    aio = load_aio_module()
    assert not inspect.iscoroutinefunction(aio.fetch_all_sync), (
        "fetch_all_sync must be a plain def that runs the loop itself"
    )
    check_sync_delegates()
    with counting_server(error_mode=False) as server:
        base = base_url(server)
        urls = [f"{base}/item/{number}" for number in (3, 1, 2)]
        assert call_bounded(lambda: aio.fetch_all_sync(urls, limit=2, timeout=5.0)) == [
            {"item": 3},
            {"item": 1},
            {"item": 2},
        ]
        # Each call runs its own event loop, so a second call works too.
        assert call_bounded(
            lambda: aio.fetch_all_sync(urls[:1], limit=1, timeout=5.0)
        ) == [{"item": 3}]
        with pytest.raises(api_error_class()) as info:
            call_bounded(
                lambda: aio.fetch_all_sync([f"{base}/missing"], limit=1, timeout=5.0)
            )
    check_404_error_chain(info.value)
