import dataclasses
import typing
from types import ModuleType

import pytest
from pckit.testing import load_work_module


def load_solution() -> ModuleType:
    # Loaded in each test body, so a broken solution.py is a failed test, not an error.
    return load_work_module()


def test_parse_version_fields() -> None:
    solution = load_solution()
    version = solution.parse_version("1.10.0")
    assert type(version) is solution.Version
    assert (version.major, version.minor, version.patch) == (1, 10, 0)
    assert [type(value) for value in (version.major, version.minor, version.patch)] == [
        int,
        int,
        int,
    ]
    assert version == solution.Version(1, 10, 0)


def test_version_is_a_dataclass() -> None:
    solution = load_solution()
    assert dataclasses.is_dataclass(solution.Version)
    names = [field.name for field in dataclasses.fields(solution.Version)]
    assert names == ["major", "minor", "patch"]
    hints = typing.get_type_hints(solution.Version)
    assert hints == {"major": int, "minor": int, "patch": int}
    assert repr(solution.Version(2, 0, 1)) == "Version(major=2, minor=0, patch=1)"


def test_versions_sort_numerically() -> None:
    solution = load_solution()
    parse = solution.parse_version
    texts = ["1.10.0", "1.2.0", "1.9.3", "0.12.1", "1.2.10"]
    ordered = ["0.12.1", "1.2.0", "1.2.10", "1.9.3", "1.10.0"]
    versions = [parse(text) for text in texts]
    assert sorted(versions) == [parse(text) for text in ordered]
    assert max(versions) == solution.Version(1, 10, 0)
    # order=True gives all four comparisons, compared field by field as numbers.
    assert parse("1.10.0") > parse("1.9.9")
    assert parse("2.0.0") >= parse("1.99.99")
    assert parse("1.2.3") <= parse("1.2.3")
    assert parse("0.9.0") < parse("0.10.0")
    assert parse("1.2.3") < parse("1.2.10")


def test_spaces_at_both_ends_and_leading_zeros() -> None:
    solution = load_solution()
    assert solution.parse_version("  1.2.3\n") == solution.Version(1, 2, 3)
    assert solution.parse_version("1.02.0") == solution.Version(1, 2, 0)
    assert solution.parse_version("123456789.0.0") == solution.Version(123456789, 0, 0)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "1.2",
        "1.2.3.4",
        "1.x.0",
        "1..0",
        "v1.2.3",
        "1.-2.0",
        "1.+2.0",
        "1. 2.0",
        "1_0.0.0",
        # Arabic-Indic digit two: isdigit() and int() accept it, the contract does not.
        "1.\u0662.0",
        "1.1234567890.0",
    ],
)
def test_bad_text_raises_value_error(text: str) -> None:
    solution = load_solution()
    with pytest.raises(ValueError):
        solution.parse_version(text)
