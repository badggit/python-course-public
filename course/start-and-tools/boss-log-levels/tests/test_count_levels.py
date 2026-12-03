from pathlib import Path

from pckit.testing import load_work_module

SAMPLE_LOG = Path(__file__).parent / "data" / "service.log"


def count_levels(text: str) -> dict[str, int]:
    # Loaded on every call from a test body, so a broken logtools.py is a failed test.
    logtools = load_work_module("logtools.py")
    counts = logtools.count_levels(text)
    # The signature promises dict[str, int]: a Mapping such as UserDict is not enough.
    assert isinstance(counts, dict), type(counts)
    # 1.0 == 1 in Python, so every test also checks that the counters are int.
    assert all(type(value) is int for value in counts.values()), counts
    return counts


def test_counts_each_level() -> None:
    # Levels first appear in the level order, so this test checks counting alone.
    text = (
        "2026-01-05 09:00:01 DEBUG api cache hit for key user-17\n"
        "2026-01-05 09:00:02 INFO api request served in 12 ms\n"
        "2026-01-05 09:00:03 INFO auth token refreshed\n"
        "2026-01-05 09:00:04 WARN worker queue has 120 jobs\n"
        "2026-01-05 09:00:05 ERROR billing payment declined\n"
    )
    counts = count_levels(text)
    assert counts == {"DEBUG": 1, "INFO": 2, "WARN": 1, "ERROR": 1}
    assert list(counts) == ["DEBUG", "INFO", "WARN", "ERROR"]
    # Fields are separated by any run of whitespace, not by exactly one space.
    assert count_levels("day  time INFO api ok\n")["INFO"] == 1
    assert count_levels("day\ttime\tINFO\tapi\tok\n")["INFO"] == 1
    # A line ends only at "\n", as in a file read line by line: "\v" is in the message.
    mixed = (
        "day time DEBUG api a\n"
        "day time INFO api first\vday time ERROR api second\n"
        "day time WARN api b\n"
        "day time ERROR api c\n"
    )
    assert count_levels(mixed) == {"DEBUG": 1, "INFO": 1, "WARN": 1, "ERROR": 1}


def test_all_levels_present_when_absent() -> None:
    text = "2026-01-05 09:00:01 INFO api request served in 12 ms\n"
    assert count_levels(text) == {"DEBUG": 0, "INFO": 1, "WARN": 0, "ERROR": 0}
    assert count_levels("") == {"DEBUG": 0, "INFO": 0, "WARN": 0, "ERROR": 0}
    # ERROR comes first, so filling the dict in order of appearance breaks key order.
    counts = count_levels("2026-01-05 09:00:01 ERROR api upstream timeout\n")
    assert counts == {"DEBUG": 0, "INFO": 0, "WARN": 0, "ERROR": 1}
    assert list(counts) == ["DEBUG", "INFO", "WARN", "ERROR"]


def test_skips_blank_and_malformed_lines() -> None:
    text = (
        "\n"
        "   \n"
        "# 2026-01-05 09:00:01 ERROR api commented out\n"
        "# ignored ERROR api message\n"
        "  # ignored ERROR api message\n"
        "2026-01-05 09:00:02 WARN api\n"
        "WARN\n"
        "  2026-01-05 09:00:03 WARN api disk is 91 percent full  \n"
        "2026-01-05 09:00:04 ERROR api upstream timeout\n"
    )
    assert count_levels(text) == {"DEBUG": 0, "INFO": 0, "WARN": 1, "ERROR": 1}


def test_unknown_level_is_ignored() -> None:
    text = (
        "2026-01-05 09:00:01 info api lower case\n"
        "2026-01-05 09:00:02 WARNING api long name\n"
        "2026-01-05 09:00:03 TRACE api not a level here\n"
        "2026-01-05 09:00:04 Error api mixed case\n"
        "2026-01-05 09:00:05 ERROR api the only record\n"
    )
    assert count_levels(text) == {"DEBUG": 0, "INFO": 0, "WARN": 0, "ERROR": 1}


def test_sample_file() -> None:
    text = SAMPLE_LOG.read_text(encoding="utf-8")
    counts = count_levels(text)
    assert counts == {"DEBUG": 1, "INFO": 4, "WARN": 1, "ERROR": 2}
    # INFO comes before DEBUG in the file, so this order is not the order of appearance.
    assert list(counts) == ["DEBUG", "INFO", "WARN", "ERROR"]


def test_calls_do_not_share_counts() -> None:
    # One module for both calls: a global dict that keeps counts between calls fails.
    logtools = load_work_module("logtools.py")
    logtools.count_levels("2026-01-05 09:00:01 INFO api request served in 12 ms\n")
    counts = logtools.count_levels("")
    assert counts == {"DEBUG": 0, "INFO": 0, "WARN": 0, "ERROR": 0}
