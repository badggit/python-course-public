from collections.abc import Iterator
from pathlib import Path
from types import GeneratorType, ModuleType

import pytest
from pckit.testing import load_work_module

SAMPLE_LOG = Path(__file__).parent / "data" / "service.log"

SAMPLE_RECORDS = [
    ("2026-01-05 09:00:01", "INFO", "api", "request served in 12 ms"),
    ("2026-01-05 09:00:02", "ERROR", "billing", "payment gateway timed out after 30 s"),
    ("2026-01-05 09:00:03", "ERROR", "api", "upstream returned 502"),
    ("2026-01-05 09:00:04", "WARN", "worker", "queue has 120 jobs"),
    ("2026-01-05 09:00:06", "ERROR", "api", "upstream returned 503"),
    ("2026-01-05 09:00:08", "ERROR", "worker", "job 88 failed"),
    ("2026-01-05 09:00:10", "ERROR", "api", "retry  2 failed"),
    ("2026-01-05 09:00:11", "INFO", "billing", "invoice 2041 paid"),
]


# Called from test bodies only, so a broken or incomplete logtools.py is a failed
# test, not a collection error.
def logtools() -> ModuleType:
    return load_work_module("logtools.py")


# A plain bool keeps pyright from narrowing the module value to an unparameterized
# GeneratorType in the test bodies.
def is_generator(value: object) -> bool:
    return isinstance(value, GeneratorType)


def test_iter_records_skips_malformed() -> None:
    lines = [
        "",
        "# 2026-01-05 09:00:01 ERROR api commented out",
        "# ignored ERROR api message",
        "2026-01-05 09:00:02 ERROR billing payment declined\n",
        "2026-01-05 09:00:03 WARN api",
        "2026-01-05 09:00:04 warn api lower case",
        "  2026-01-05 09:00:05 INFO worker job  88 started  ",
    ]
    assert list(logtools().iter_records(lines)) == [
        ("2026-01-05 09:00:02", "ERROR", "billing", "payment declined"),
        ("2026-01-05 09:00:05", "INFO", "worker", "job  88 started"),
    ]
    with SAMPLE_LOG.open(encoding="utf-8") as sample:
        assert list(logtools().iter_records(sample)) == SAMPLE_RECORDS


def test_iter_records_is_lazy() -> None:
    read: list[str] = []

    def source() -> Iterator[str]:
        for line in (
            "# 2026-01-05 09:00:01 INFO api header comment",
            "2026-01-05 09:00:02 INFO api first record",
            "",
            "2026-01-05 09:00:03 ERROR billing second record",
        ):
            read.append(line)
            yield line
        raise AssertionError("iter_records read past the records it was asked for")

    records = logtools().iter_records(source())
    # The returned object must be a generator, as the README asks; a plain function that
    # returns a generator expression passes too and keeps the same lazy contract.
    assert is_generator(records)
    assert read == []
    assert next(records) == ("2026-01-05 09:00:02", "INFO", "api", "first record")
    assert len(read) == 2
    assert next(records) == (
        "2026-01-05 09:00:03",
        "ERROR",
        "billing",
        "second record",
    )
    assert len(read) == 4


def test_filter_records_by_level_and_service() -> None:
    filter_records = logtools().filter_records
    errors = filter_records(SAMPLE_RECORDS, levels={"ERROR"})
    assert iter(errors) is errors
    # An iterator over a prebuilt list also passes `iter(x) is x`; only a source that
    # counts its reads and breaks on the next one shows that nothing is read ahead.
    read: list[tuple[str, str, str, str]] = []

    def source() -> Iterator[tuple[str, str, str, str]]:
        for record in SAMPLE_RECORDS[:2]:
            read.append(record)
            yield record
        raise AssertionError("filter_records read past the record it was asked for")

    lazy = filter_records(source(), levels={"ERROR"})
    assert is_generator(lazy)
    assert read == []
    assert next(lazy) == SAMPLE_RECORDS[1]
    assert len(read) == 2
    assert [record[0][11:] for record in errors] == [
        "09:00:02",
        "09:00:03",
        "09:00:06",
        "09:00:08",
        "09:00:10",
    ]
    assert list(filter_records(SAMPLE_RECORDS, service="billing")) == [
        SAMPLE_RECORDS[1],
        SAMPLE_RECORDS[7],
    ]
    assert list(
        filter_records(SAMPLE_RECORDS, levels=["WARN", "ERROR"], service="worker")
    ) == [SAMPLE_RECORDS[3], SAMPLE_RECORDS[5]]
    assert list(filter_records(SAMPLE_RECORDS)) == SAMPLE_RECORDS
    assert list(filter_records(SAMPLE_RECORDS, levels=())) == []
    assert list(filter_records(SAMPLE_RECORDS, service="cron")) == []
    # Only None turns the service filter off; an empty name matches no record.
    assert list(filter_records(SAMPLE_RECORDS, service="")) == []


def test_filter_records_needs_keywords() -> None:
    filter_records = logtools().filter_records
    with pytest.raises(TypeError):
        filter_records(SAMPLE_RECORDS, {"ERROR"})
    with pytest.raises(TypeError):
        filter_records(SAMPLE_RECORDS, None, "api")
    assert list(filter_records(SAMPLE_RECORDS, levels={"ERROR"}, service="api")) == [
        SAMPLE_RECORDS[2],
        SAMPLE_RECORDS[4],
        SAMPLE_RECORDS[6],
    ]


def test_top_services_orders_by_count() -> None:
    text = (
        "2026-01-05 09:00:01 ERROR worker job 88 failed\n"
        "2026-01-05 09:00:02 ERROR api upstream returned 502\n"
        "2026-01-05 09:00:03 INFO billing invoice 2041 paid\n"
        "2026-01-05 09:00:04 ERROR api upstream returned 503\n"
        "2026-01-05 09:00:05 ERROR billing payment declined\n"
        "2026-01-05 09:00:06 ERROR api upstream returned 504\n"
        "2026-01-05 09:00:07 ERROR worker job 89 failed\n"
        "2026-01-05 09:00:08 ERROR auth token expired\n"
        "2026-01-05 09:00:09 ERROR worker job 90 failed\n"
        "2026-01-05 09:00:10 ERROR worker job 91 failed\n"
        "2026-01-05 09:00:11 ERROR billing payment declined\n"
    )
    top_services = logtools().top_services
    assert top_services(text, "ERROR") == [("worker", 4), ("api", 3), ("billing", 2)]
    assert top_services(text, "ERROR", 2) == [("worker", 4), ("api", 3)]
    assert top_services(text, "ERROR", limit=10) == [
        ("worker", 4),
        ("api", 3),
        ("billing", 2),
        ("auth", 1),
    ]
    assert top_services(text, "INFO") == [("billing", 1)]
    # 3.0 == 3 in Python, so equality alone accepts float counts.
    ranked = top_services(text, "ERROR", limit=10)
    assert all(type(count) is int for _, count in ranked), ranked
    assert top_services(text, "DEBUG") == []


def test_top_services_breaks_ties_by_name() -> None:
    top_services = logtools().top_services
    text = SAMPLE_LOG.read_text(encoding="utf-8")
    assert top_services(text, "ERROR") == [("api", 3), ("billing", 1), ("worker", 1)]
    assert top_services(text, "ERROR", 2) == [("api", 3), ("billing", 1)]
    assert top_services(text, "INFO") == [("api", 1), ("billing", 1)]
    assert top_services(text, "INFO", 1) == [("api", 1)]
    # worker comes first in the text, so a sort without the name key keeps it first.
    tied = (
        "2026-01-05 09:00:01 ERROR worker job 88 failed\n"
        "2026-01-05 09:00:02 ERROR worker job 89 failed\n"
        "2026-01-05 09:00:03 ERROR api upstream returned 502\n"
        "2026-01-05 09:00:04 ERROR api upstream returned 503\n"
    )
    assert top_services(tied, "ERROR", 1) == [("api", 2)]
    assert top_services(tied, "ERROR") == [("api", 2), ("worker", 2)]


def test_text_and_file_give_the_same_records(tmp_path: Path) -> None:
    module = logtools()
    # str.splitlines() also ends a line at "\v", "\f" or "\u2028", a file does not.
    text = (
        "2026-01-05 09:00:01 INFO api first\v2026-01-05 09:00:02 ERROR api second\r\n"
        "2026-01-05 09:00:03 WARN worker queue\f2026-01-05 09:00:04 ERROR db third\n"
        "2026-01-05 09:00:05 ERROR api fourth\u20282026-01-05 09:00:06 ERROR db fifth\n"
    )
    path = tmp_path / "mixed.log"
    path.write_text(text, encoding="utf-8", newline="")
    with path.open(encoding="utf-8") as lines:
        records = list(module.iter_records(lines))
    first = "first\v2026-01-05 09:00:02 ERROR api second"
    queue = "queue\f2026-01-05 09:00:04 ERROR db third"
    fourth = "fourth\u20282026-01-05 09:00:06 ERROR db fifth"
    assert records == [
        ("2026-01-05 09:00:01", "INFO", "api", first),
        ("2026-01-05 09:00:03", "WARN", "worker", queue),
        ("2026-01-05 09:00:05", "ERROR", "api", fourth),
    ]
    assert list(module.iter_records(text.split("\n"))) == records
    levels = dict.fromkeys(("DEBUG", "INFO", "WARN", "ERROR"), 0)
    for _, level, _, _ in records:
        levels[level] += 1
    assert module.count_levels(text) == levels
    assert module.top_services(text, "ERROR") == [("api", 1)]
    assert module.summarize_by_service(text) == {
        "api": {"DEBUG": 0, "INFO": 1, "WARN": 0, "ERROR": 1},
        "worker": {"DEBUG": 0, "INFO": 0, "WARN": 1, "ERROR": 0},
    }


def test_top_services_rejects_bad_limit() -> None:
    top_services = logtools().top_services
    text = SAMPLE_LOG.read_text(encoding="utf-8")
    for limit in (0, -1):
        with pytest.raises(ValueError):
            top_services(text, "ERROR", limit)
    assert top_services(text, "WARN", 1) == [("worker", 1)]
