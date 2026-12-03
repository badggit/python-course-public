from types import ModuleType

from pckit.testing import load_work_module


# Called from test bodies only, so a broken solution.py is a failed test.
def solution() -> ModuleType:
    return load_work_module()


def test_add_tag_appends() -> None:
    tags = ["api", "db"]
    result = solution().add_tag("auth", tags)
    assert result == ["api", "db", "auth"]
    # The given list is extended in place and returned, not copied.
    assert result is tags


def test_empty_list_is_extended_in_place() -> None:
    # An empty list is falsy, so `tags or []` would replace it with a new list.
    tags: list[str] = []
    result = solution().add_tag("api", tags)
    assert result is tags
    assert tags == ["api"]


def test_default_list_is_fresh() -> None:
    # One loaded module for every call: a shared default would keep earlier tags.
    module = solution()
    first = module.add_tag("api")
    second = module.add_tag("db")
    assert first == ["api"]
    assert second == ["db"]
    assert first is not second
    module.add_tag("web", first)
    assert module.add_tag("auth") == ["auth"]
    # An explicit None means the same as a missing list.
    assert module.add_tag("db", None) == ["db"]
