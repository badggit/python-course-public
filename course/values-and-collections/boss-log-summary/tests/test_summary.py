from pathlib import Path

from pckit.testing import load_work_module

SAMPLE_LOG = Path(__file__).parent / "data" / "service.log"


# Both helpers load logtools.py on every call from a test body, so a broken or
# incomplete file is a failed test, not a collection error.
def parse_line(line: str) -> tuple[str, str, str, str] | None:
    logtools = load_work_module("logtools.py")
    return logtools.parse_line(line)


def summarize_by_service(text: str) -> dict[str, dict[str, int]]:
    logtools = load_work_module("logtools.py")
    summary = logtools.summarize_by_service(text)
    # 1.0 == 1 in Python, so every test also checks that the counters are int.
    for counts in summary.values():
        assert all(type(count) is int for count in counts.values()), summary
    return summary


def test_parse_line_splits_fields() -> None:
    assert parse_line("2026-01-05 09:00:01 INFO api request served in 12 ms") == (
        "2026-01-05 09:00:01",
        "INFO",
        "api",
        "request served in 12 ms",
    )
    assert parse_line("  2026-01-05 09:00:02 ERROR billing payment declined  \n") == (
        "2026-01-05 09:00:02",
        "ERROR",
        "billing",
        "payment declined",
    )
    # Date and time are not validated: any two fields before the level count.
    assert parse_line("day time INFO api ok") == ("day time", "INFO", "api", "ok")
    assert parse_line("day  time INFO  api ok") == ("day time", "INFO", "api", "ok")


def test_parse_line_rejects_malformed() -> None:
    for line in (
        "",
        "   ",
        "# 2026-01-05 09:00:01 ERROR api commented out",
        "# ignored ERROR api message",
        "  # ignored ERROR api message",
        "2026-01-05 09:00:02 WARN api",
        "WARN",
        "2026-01-05 09:00:03 info api lower case",
        "2026-01-05 09:00:04 WARNING api long name",
        "2026-01-05 09:00:05 TRACE api not a level here",
    ):
        assert parse_line(line) is None, line


def test_message_keeps_spaces() -> None:
    record = parse_line(
        "2026-01-05 09:00:01 WARN worker job  88 took   340 ms, ERROR 0"
    )
    assert record == (
        "2026-01-05 09:00:01",
        "WARN",
        "worker",
        "job  88 took   340 ms, ERROR 0",
    )


def test_services_are_counted_separately() -> None:
    text = (
        "2026-01-05 09:00:01 INFO worker job 88 started\n"
        "2026-01-05 09:00:02 ERROR billing payment declined\n"
        "2026-01-05 09:00:03 INFO api request served in 12 ms\n"
        "2026-01-05 09:00:04 INFO worker job 88 finished\n"
    )
    summary = summarize_by_service(text)
    assert summary == {
        "api": {"DEBUG": 0, "INFO": 1, "WARN": 0, "ERROR": 0},
        "billing": {"DEBUG": 0, "INFO": 0, "WARN": 0, "ERROR": 1},
        "worker": {"DEBUG": 0, "INFO": 2, "WARN": 0, "ERROR": 0},
    }
    assert list(summary) == ["api", "billing", "worker"]


def test_summary_has_all_levels() -> None:
    text = (
        "2026-01-05 09:00:01 WARN api disk is 91 percent full\n"
        "2026-01-05 09:00:02 info ghost lower case is not a record\n"
        "# 2026-01-05 09:00:03 ERROR ghost commented out\n"
    )
    summary = summarize_by_service(text)
    assert summary == {"api": {"DEBUG": 0, "INFO": 0, "WARN": 1, "ERROR": 0}}
    assert list(summary["api"]) == ["DEBUG", "INFO", "WARN", "ERROR"]
    assert summarize_by_service("") == {}
    # A line ends only at "\n", so the ERROR after "\v" is part of the WARN message.
    mixed = summarize_by_service("day time WARN api disk\vday time ERROR db down\n")
    assert mixed == {"api": {"DEBUG": 0, "INFO": 0, "WARN": 1, "ERROR": 0}}


def test_summary_sample_file() -> None:
    text = SAMPLE_LOG.read_text(encoding="utf-8")
    summary = summarize_by_service(text)
    assert summary == {
        "api": {"DEBUG": 1, "INFO": 2, "WARN": 0, "ERROR": 1},
        "auth": {"DEBUG": 0, "INFO": 1, "WARN": 0, "ERROR": 0},
        "billing": {"DEBUG": 0, "INFO": 0, "WARN": 1, "ERROR": 1},
        "worker": {"DEBUG": 0, "INFO": 1, "WARN": 0, "ERROR": 0},
    }
    assert list(summary) == ["api", "auth", "billing", "worker"]
