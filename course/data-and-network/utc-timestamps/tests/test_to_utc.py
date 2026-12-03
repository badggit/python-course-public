from types import ModuleType

import pytest
from pckit.testing import load_work_module


def load_solution() -> ModuleType:
    # Loaded in each test body, so a broken solution.py is a failed test, not an error.
    return load_work_module()


def test_utc_stays_utc() -> None:
    solution = load_solution()
    assert solution.to_utc("2026-03-01T08:00:00+00:00") == "2026-03-01T08:00:00+00:00"
    # "Z" is UTC too, and the answer always uses the "+00:00" form of isoformat().
    assert solution.to_utc("2026-03-01T08:00:00Z") == "2026-03-01T08:00:00+00:00"


def test_offset_is_converted() -> None:
    solution = load_solution()
    assert solution.to_utc("2026-03-01T10:00:00+02:00") == "2026-03-01T08:00:00+00:00"


def test_negative_offset_moves_to_next_day() -> None:
    solution = load_solution()
    assert solution.to_utc("2026-03-01T23:30:00-05:00") == "2026-03-02T04:30:00+00:00"


def test_half_hour_offset() -> None:
    solution = load_solution()
    assert solution.to_utc("2026-03-01T10:00:00+05:30") == "2026-03-01T04:30:00+00:00"


def test_fraction_of_a_second_is_kept() -> None:
    solution = load_solution()
    assert (
        solution.to_utc("2026-03-01T10:00:00.250+02:00")
        == "2026-03-01T08:00:00.250000+00:00"
    )


def test_result_is_a_string() -> None:
    solution = load_solution()
    assert isinstance(solution.to_utc("2026-03-01T10:00:00+02:00"), str)


def test_without_offset_raises_value_error() -> None:
    solution = load_solution()
    # A naive timestamp names no moment: astimezone() would guess the local zone.
    with pytest.raises(ValueError):
        solution.to_utc("2026-03-01T10:00:00")


def test_not_a_timestamp_raises_value_error() -> None:
    solution = load_solution()
    with pytest.raises(ValueError):
        solution.to_utc("yesterday at noon")
