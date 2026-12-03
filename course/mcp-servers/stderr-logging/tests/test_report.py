import pytest
from pckit.testing import load_work_module


def test_report_writes_message(capsys: pytest.CaptureFixture[str]) -> None:
    solution = load_work_module()
    solution.report("api slow")
    captured = capsys.readouterr()
    # Either stream is fine here: test_report_writes_to_stderr checks the stream.
    assert "api slow" in captured.out + captured.err


def test_report_writes_to_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    solution = load_work_module()
    solution.report("api slow")
    captured = capsys.readouterr()
    # stdout of an MCP server is the protocol channel, so nothing may land there.
    assert captured.out == "", captured.out
    assert captured.err == "api slow\n"


def test_report_one_line_per_call(capsys: pytest.CaptureFixture[str]) -> None:
    solution = load_work_module()
    solution.report("api slow")
    solution.report("auth down")
    captured = capsys.readouterr()
    assert captured.err.splitlines() == ["api slow", "auth down"]
    assert captured.err.endswith("\n")


def test_report_returns_none(capsys: pytest.CaptureFixture[str]) -> None:
    solution = load_work_module()
    assert solution.report("api slow") is None
    assert capsys.readouterr().err == "api slow\n"
    assert solution.report("") is None
    captured = capsys.readouterr()
    assert captured.out == "", captured.out
    assert captured.err == "\n"
