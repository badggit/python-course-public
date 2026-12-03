import ast
import importlib
import subprocess
import sys
from collections import Counter
from pathlib import Path

from pckit.testing import load_work_module, work_dir

SAMPLE_LOG = Path(__file__).parent / "data" / "service.log"
REEXPORTED = (
    "count_levels",
    "parse_line",
    "summarize_by_service",
    "iter_records",
    "filter_records",
    "top_services",
)


# The package is checked through its own entry point, the way a colleague runs it.
def run_devkit(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "devkit", *args],
        cwd=work_dir(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )


# The README shows the output for the sample log, so a second file with other
# counts makes sure the command really reads the file it is given.
def test_levels_command_prints_counts(tmp_path: Path) -> None:
    result = run_devkit("levels", str(SAMPLE_LOG))
    assert result.returncode == 0, result.stderr
    assert result.stdout == "DEBUG 0\nINFO 2\nWARN 1\nERROR 5\n"
    other_log = tmp_path / "night.log"
    other_log.write_text(
        "2026-01-06 02:00:01 DEBUG cron tick\n"
        "2026-01-06 02:00:02 DEBUG cron tick\n"
        "2026-01-06 02:00:03 DEBUG cron tick\n"
        "2026-01-06 02:00:04 WARN disk usage is 91 percent\n"
        "2026-01-06 02:00:05 ERROR backup copy failed: нет места\n",
        encoding="utf-8",
    )
    result = run_devkit("levels", str(other_log))
    assert result.returncode == 0, result.stderr
    assert result.stdout == "DEBUG 3\nINFO 0\nWARN 1\nERROR 1\n"
    # An unguarded main() call would also answer "-m devkit", but it would run
    # (and fail on the missing arguments) every time the module is imported.
    imported = subprocess.run(
        [
            sys.executable,
            "-c",
            "from devkit.__main__ import main; assert callable(main)",
        ],
        cwd=work_dir(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    assert imported.returncode == 0, imported.stderr
    assert imported.stdout == "", imported.stdout
    assert imported.stderr == "", imported.stderr


# The usage error follows the argparse format, so the argparse CLI of the next
# step still passes this test.
def test_levels_command_without_file_fails() -> None:
    sample = str(SAMPLE_LOG)
    for args in (("levels",), (), ("summary", sample), ("levels", sample, "extra")):
        result = run_devkit(*args)
        assert result.returncode == 2, (args, result.stderr)
        assert result.stderr.startswith("usage: devkit"), (args, result.stderr)
        assert result.stdout == "", args


# A star import or a module with more code would still hand out the same function
# objects, so the file itself must hold only the six explicit re-export lines.
# A lazy import (PEP 810) or several imports joined with ";" on one line are not
# the plain one-name-per-line form either.
def reexport_lines_problem(source: str) -> str | None:
    seen: list[str] = []
    body = ast.parse(source).body
    # Statements are counted per AST line number, so a trailing ";" or a comment
    # is fine and only a second statement on the same line is rejected.
    per_line = Counter(statement.lineno for statement in body)
    for statement in body:
        if not isinstance(statement, ast.ImportFrom):
            return f"line {statement.lineno} is not a re-export import"
        if statement.is_lazy != 0:
            return f"line {statement.lineno} is a lazy import"
        if statement.end_lineno != statement.lineno:
            return f"line {statement.lineno} is not one import on its own line"
        if per_line[statement.lineno] > 1:
            return f"line {statement.lineno} holds more than one statement"
        if statement.module != "devkit.logs" or statement.level != 0:
            return f"line {statement.lineno} does not import from devkit.logs"
        if len(statement.names) != 1:
            return f"line {statement.lineno} imports more than one name"
        alias = statement.names[0]
        if alias.name not in REEXPORTED or alias.asname != alias.name:
            expected = "from devkit.logs import NAME as NAME"
            return f"line {statement.lineno} is not '{expected}'"
        seen.append(alias.name)
    if sorted(seen) != sorted(REEXPORTED):
        return f"expected one re-export line for each of {', '.join(REEXPORTED)}"
    return None


# Without devkit/__init__.py the folder is still importable as a namespace
# package, so the file must exist and hold only the module docstring.
def package_init_problem(path: Path) -> str | None:
    if not path.is_file():
        return "devkit/__init__.py is missing: devkit must be a regular package"
    # A BOM-saved file is valid Python, but "utf-8" keeps the BOM in the text.
    body = ast.parse(path.read_text(encoding="utf-8-sig")).body
    docstring_only = (
        len(body) == 1
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    )
    if not docstring_only:
        return "devkit/__init__.py must hold only a module docstring"
    return None


# A step 3 logtools.py kept next to the package would pass the behavior checks on
# its own, so every name must be the very function object of devkit.logs.
def test_logtools_still_works() -> None:
    init_problem = package_init_problem(work_dir() / "devkit" / "__init__.py")
    assert init_problem is None, init_problem
    lazy_lines = "".join(
        f"lazy from devkit.logs import {name} as {name}\n" for name in REEXPORTED
    )
    joined_line = "; ".join(
        f"from devkit.logs import {name} as {name}" for name in REEXPORTED
    )
    for bad_source in (lazy_lines, joined_line + "\n"):
        assert reexport_lines_problem(bad_source) is not None, bad_source
    source = (work_dir() / "logtools.py").read_text(encoding="utf-8-sig")
    problem = reexport_lines_problem(source)
    assert problem is None, problem
    form_feed_header = "# header\f" + "x" * 100 + "\n"
    problem = reexport_lines_problem(form_feed_header + source)
    assert problem is None, problem
    problem = reexport_lines_problem("\f" + source)
    assert problem is None, problem
    semicolons = "".join(
        f"from devkit.logs import {name} as {name};\n" for name in REEXPORTED
    )
    problem = reexport_lines_problem(semicolons)
    assert problem is None, problem
    logtools = load_work_module("logtools.py")
    package_logs = importlib.import_module("devkit.logs")
    # Later steps import LEVELS from devkit.logs, so a renamed constant breaks them.
    assert package_logs.LEVELS == ("DEBUG", "INFO", "WARN", "ERROR")
    for name in REEXPORTED:
        function = getattr(logtools, name)
        assert function is getattr(package_logs, name), name
        assert function.__module__ == "devkit.logs", name
    text = SAMPLE_LOG.read_text(encoding="utf-8")
    assert logtools.count_levels(text) == {"DEBUG": 0, "INFO": 2, "WARN": 1, "ERROR": 5}
    assert logtools.parse_line("2026-01-05 09:00:01 INFO api request served") == (
        "2026-01-05 09:00:01",
        "INFO",
        "api",
        "request served",
    )
    assert list(logtools.summarize_by_service(text)) == ["api", "billing", "worker"]
    assert logtools.top_services(text, "ERROR", 2) == [("api", 3), ("billing", 1)]
    errors = logtools.filter_records(
        logtools.iter_records(text.split("\n")), levels={"ERROR"}
    )
    assert len(list(errors)) == 5
