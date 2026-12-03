from pckit.testing import load_work_module


def summary_line(level: str, count: int) -> str:
    # Loaded on every call from a test body, so a broken solution.py is a failed test.
    solution = load_work_module()
    result = solution.summary_line(level, count)
    assert isinstance(result, str), type(result)
    return result


def test_summary_line_plural() -> None:
    assert summary_line("ERROR", 3) == "ERROR: 3 lines"
    assert summary_line("WARN", 12) == "WARN: 12 lines"


def test_summary_line_zero_is_plural() -> None:
    assert summary_line("DEBUG", 0) == "DEBUG: 0 lines"


def test_summary_line_singular() -> None:
    assert summary_line("ERROR", 1) == "ERROR: 1 line"
    assert summary_line("INFO", 1) == "INFO: 1 line"
