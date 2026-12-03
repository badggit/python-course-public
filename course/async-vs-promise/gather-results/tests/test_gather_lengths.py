import asyncio
import inspect
from types import ModuleType

import pytest
from pckit.testing import load_work_module


def run_gather(solution: ModuleType, words: list[str]) -> object:
    result = asyncio.run(solution.gather_lengths(words))
    if isinstance(result, list):
        # Coroutines that were never awaited are closed, so the failure is the assert
        # below and not a pile of "never awaited" warnings.
        for item in result:
            if inspect.iscoroutine(item):
                item.close()
    return result


def lengths(words: list[str]) -> object:
    # Loaded on every call from a test body, so a broken solution.py is a failed test.
    return run_gather(load_work_module(), words)


def test_gather_lengths_values() -> None:
    result = lengths(["api", "billing", "auth"])
    assert isinstance(result, list), type(result)
    kinds = [type(item).__name__ for item in result]
    assert kinds == ["int", "int", "int"], kinds
    assert result == [3, 7, 4]


def test_gather_lengths_order() -> None:
    # "api" is ready first and "billing" last, but the result follows the input order.
    assert lengths(["billing", "api", "auth"]) == [7, 3, 4]
    assert lengths(["auth"]) == [4]
    assert lengths([]) == []


def test_gather_lengths_repeated_word() -> None:
    assert lengths(["api", "api"]) == [3, 3]


def test_gather_runs_together(monkeypatch: pytest.MonkeyPatch) -> None:
    solution = load_work_module()
    events: list[str] = []

    async def logged_length(word: str) -> int:
        events.append(f"start {word}")
        await asyncio.sleep(0)
        events.append(f"end {word}")
        return len(word)

    monkeypatch.setattr(solution, "word_length", logged_length)
    assert run_gather(solution, ["api", "auth"]) == [3, 4]
    assert sorted(events) == ["end api", "end auth", "start api", "start auth"], events
    # Awaiting one word after another would end the first call before the second starts.
    first_end = min(events.index("end api"), events.index("end auth"))
    assert events.index("start api") < first_end, events
    assert events.index("start auth") < first_end, events
