import typing
from collections.abc import Sequence
from types import ModuleType

from pckit.testing import load_work_module


# Called from test bodies only, so a broken solution.py is a failed test.
def solution() -> ModuleType:
    return load_work_module()


def test_first_item() -> None:
    first_or_none = solution().first_or_none
    assert first_or_none(["api", "billing"]) == "api"
    assert first_or_none(items=["api"]) == "api"
    assert first_or_none((8080, 8081)) == 8080
    # A string and a range are sequences too.
    assert first_or_none("api") == "a"
    assert first_or_none(range(3, 6)) == 3


def test_falsy_first_item_is_kept() -> None:
    # Only an empty sequence gives None; a falsy first item is still the first item.
    first_or_none = solution().first_or_none
    assert first_or_none([0, 1]) == 0
    assert first_or_none(["", "api"]) == ""


def test_empty_sequence_gives_none() -> None:
    first_or_none = solution().first_or_none
    assert first_or_none([]) is None
    assert first_or_none(()) is None
    assert first_or_none("") is None
    assert first_or_none(range(0)) is None


def test_signature_is_generic() -> None:
    first_or_none = solution().first_or_none
    # __type_params__ holds the declared type parameters; get_type_hints evaluates the
    # annotations, so a correct result with a non-generic signature still fails here.
    (type_param,) = first_or_none.__type_params__
    # A bound like [T: int] would reject the list of strings from the task.
    assert type_param.__bound__ is None
    assert type_param.__constraints__ == ()
    hints = typing.get_type_hints(first_or_none)
    assert hints["items"] == Sequence[type_param]
    assert hints["return"] == (type_param | None)
