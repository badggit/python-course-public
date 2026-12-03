from pathlib import Path

from pckit.testing import load_work_module

SAMPLE_LOG = Path(__file__).parent / "data" / "service.log"


def first_line(text: str) -> str:
    # Loaded on every call from a test body, so a broken solution.py is a failed test.
    solution = load_work_module()
    result = solution.first_line(text)
    assert isinstance(result, str), type(result)
    return result


def test_first_line_of_simple_log() -> None:
    text = (
        "2026-01-05 09:00:01 INFO api request served in 12 ms\n"
        "2026-01-05 09:00:02 WARN api slow response\n"
    )
    assert first_line(text) == "2026-01-05 09:00:01 INFO api request served in 12 ms"
    # A text without a final line break still has its first line.
    assert first_line("2026-01-05 09:00:03 ERROR auth down") == (
        "2026-01-05 09:00:03 ERROR auth down"
    )


def test_strips_spaces_at_both_ends() -> None:
    record = "2026-01-05 09:00:01 INFO api ok"
    assert first_line(f"   {record}  \n") == record
    assert first_line(f"\t{record}\t\n") == record
    # strip() also removes other whitespace such as "\v" and "\f" at the ends.
    assert first_line("\vINFO\f") == "INFO"
    # Spaces inside the line belong to it.
    assert first_line("  INFO  api  ok  \n") == "INFO  api  ok"
    # A comment is a non-empty line here; only the boss skips comments as records.
    assert first_line("  # comment\nINFO api ok") == "# comment"


def test_skips_leading_blank_lines() -> None:
    text = "\n   \n\t\n2026-01-05 09:00:02 WARN api slow response\nlater line\n"
    assert first_line(text) == "2026-01-05 09:00:02 WARN api slow response"


def test_crlf_line_ends() -> None:
    text = "\r\n2026-01-05 09:00:01 INFO api ok\r\n2026-01-05 09:00:02 WARN api b\r\n"
    assert first_line(text) == "2026-01-05 09:00:01 INFO api ok"


def test_line_ends_only_at_newline() -> None:
    # The log contract splits a text only at "\n"; "\v" stays inside the line.
    text = "2026-01-05 09:00:01 INFO api a\vb\n2026-01-05 09:00:02 WARN api c\n"
    assert first_line(text) == "2026-01-05 09:00:01 INFO api a\vb"


def test_no_lines_gives_empty_string() -> None:
    assert first_line("") == ""
    assert first_line("\n   \n\t\n") == ""


def test_sample_file() -> None:
    text = SAMPLE_LOG.read_text(encoding="utf-8")
    assert first_line(text) == "2026-01-05 09:00:01 INFO api request served in 12 ms"
