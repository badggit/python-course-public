import importlib
import re
import sys
import time
from abc import ABCMeta
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType

import pytest
from pckit.testing import work_dir


def timed_line(label: str) -> str:
    return re.escape(label) + r" took \d+\.\d{3} s\n"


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


def load_helpers_module() -> ModuleType:
    return load_devkit_module("helpers")


# Raises the given errors one per call, then returns "ok"; calls holds every call.
# Call number N raises errors[N - 1]; a None there, or a call past the list, succeeds.
class Flaky:
    def __init__(
        self, errors: Sequence[BaseException | None], result: object = "ok"
    ) -> None:
        self.errors = errors
        self.result = result
        self.calls: list[tuple[tuple[object, ...], dict[str, object]]] = []

    def __call__(self, *args: object, **kwargs: object) -> object:
        self.calls.append((args, kwargs))
        if len(self.calls) <= len(self.errors):
            error = self.errors[len(self.calls) - 1]
            if error is not None:
                raise error
        return self.result


def decorate(
    helpers: ModuleType, flaky: Flaky, *args: object, **kwargs: object
) -> Callable[..., object]:
    decorator = helpers.retry(*args, **kwargs)
    decorated: Callable[..., object] = decorator(flaky)
    return decorated


# A BaseException outside Exception, the way KeyboardInterrupt and SystemExit are.
class Interrupt(BaseException):
    pass


class Transient(Exception, metaclass=ABCMeta):
    pass


class Glitch(Exception):
    pass


Transient.register(Glitch)


def test_retry_retries_until_success() -> None:
    helpers = load_helpers_module()
    flaky = Flaky([ValueError("first"), ValueError("second")])
    fetch = decorate(helpers, flaky, 3)
    assert fetch("api", timeout=2.5) == "ok"
    # Every call gets the same arguments; the third one succeeds.
    assert flaky.calls == [(("api",), {"timeout": 2.5})] * 3

    # Every call of the decorated function gets its own attempts: a budget shared
    # across calls would be used up by the first call here.
    twice = Flaky([ValueError("first"), None, ValueError("second"), None])
    fetch_twice = decorate(helpers, twice, 2)
    assert fetch_twice() == "ok"
    assert fetch_twice() == "ok", "each call must get its own times attempts"
    assert len(twice.calls) == 4

    # A call that succeeds at once is made only once.
    once = Flaky([])
    assert decorate(helpers, once, 3)() == "ok"
    assert len(once.calls) == 1

    # A falsy result is still a success: retry must not judge success by the value.
    zero = Flaky([], result=0)
    zero_result = decorate(helpers, zero, 3)()
    # 0 == False in Python, so the type is checked too.
    assert type(zero_result) is int and zero_result == 0, (
        f"the result 0 must come back as is, got {zero_result!r}"
    )
    assert len(zero.calls) == 1, "a call that returned 0 must not be retried"

    # times=1 is a single call with no retry.
    single = Flaky([ValueError("only")])
    with pytest.raises(ValueError, match="only"):
        decorate(helpers, single, 1)()
    assert len(single.calls) == 1

    # A bad count fails when the decorator is created, before any call.
    for times in (0, -1):
        with pytest.raises(ValueError):
            helpers.retry(times)


def test_retry_reraises_last_error() -> None:
    helpers = load_helpers_module()
    errors: list[BaseException] = [ValueError(f"attempt {n}") for n in (1, 2, 3)]
    flaky = Flaky(errors)
    with pytest.raises(ValueError) as info:
        decorate(helpers, flaky, 3)()
    # The error object of the third call goes out as is, not a new or wrapped one.
    assert info.value is errors[2]
    assert len(flaky.calls) == 3


def test_retry_ignores_other_exceptions() -> None:
    helpers = load_helpers_module()
    # Only the listed types are retried; another type goes out after the first call.
    other = Flaky([KeyError("service")])
    with pytest.raises(KeyError):
        decorate(helpers, other, 3, exceptions=(ValueError,))()
    assert len(other.calls) == 1

    # As in an except clause, subclasses of a listed type count, and every type of the
    # tuple is retried.
    mixed = Flaky([KeyError("service"), TimeoutError("slow")])
    assert decorate(helpers, mixed, 3, exceptions=(LookupError, OSError))() == "ok"
    assert len(mixed.calls) == 3

    # The default (Exception,) does not catch a BaseException outside Exception.
    interrupted = Flaky([Interrupt()])
    with pytest.raises(Interrupt):
        decorate(helpers, interrupted, 3)()
    assert len(interrupted.calls) == 1

    # isinstance sees a virtual subclass made by ABC.register; except does not.
    assert isinstance(Glitch("cache"), Transient)
    virtual = Flaky([Glitch("cache")])
    with pytest.raises(Glitch):
        decorate(helpers, virtual, 3, exceptions=(Transient,))()
    assert len(virtual.calls) == 1, (
        "a type registered with Transient.register is not caught by except Transient:"
    )


def test_retry_keeps_function_name() -> None:
    helpers = load_helpers_module()

    def fetch_status(service: str) -> str:
        """Return the status of a service."""
        return f"{service}: up"

    # PYTHONOPTIMIZE=2 strips docstrings, so the test sets its own one.
    fetch_status.__doc__ = "Return the status of a service."
    decorated: Callable[[str], str] = helpers.retry(2)(fetch_status)
    assert decorated.__name__ == "fetch_status"
    assert decorated.__doc__ == fetch_status.__doc__
    # functools.wraps also leaves the original function in __wrapped__.
    assert getattr(decorated, "__wrapped__", None) is fetch_status
    assert decorated("api") == "api: up"


def test_timed_writes_to_stderr(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    helpers = load_helpers_module()
    with helpers.timed("load repos") as value:
        assert value is None
        # Nothing is written before the block ends.
        assert capsys.readouterr() == ("", "")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert re.fullmatch(timed_line("load repos"), captured.err), captured.err
    # A controlled clock: it shows 1.0 until the block switches it to 3.5, so a correct
    # timed reads 1.0 on enter and 3.5 on exit, and the block took 2.5 s.
    # pytest keeps its own perf_counter name, so only time.perf_counter is patched.
    now = [1.0]
    reads: list[float] = []

    def fake_perf_counter() -> float:
        reads.append(now[0])
        return now[0]

    monkeypatch.setattr(time, "perf_counter", fake_perf_counter)
    with helpers.timed("load repos"):
        assert reads == [1.0], (
            "timed must read time.perf_counter() once on enter, before the block runs; "
            f"before the block it read {len(reads)} times"
        )
        now[0] = 3.5
    assert reads == [1.0, 3.5], (
        "timed must read time.perf_counter() exactly twice: once on enter and once "
        f"after the block, got {len(reads)} reads"
    )
    captured = capsys.readouterr()
    assert captured == ("", "load repos took 2.500 s\n"), (
        "timed must take both readings from time.perf_counter()"
    )


def test_timed_reports_on_error(capsys: pytest.CaptureFixture[str]) -> None:
    helpers = load_helpers_module()
    error = RuntimeError("boom")
    with pytest.raises(RuntimeError) as info, helpers.timed("sync"):
        raise error
    # The error of the block goes out as is: timed neither swallows nor replaces it.
    assert info.value is error
    captured = capsys.readouterr()
    assert captured.out == ""
    assert re.fullmatch(timed_line("sync"), captured.err), captured.err
