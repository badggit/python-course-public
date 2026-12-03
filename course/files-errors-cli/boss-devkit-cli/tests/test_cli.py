import importlib
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest
from pckit.testing import work_dir

SAMPLE_LOG = Path(__file__).parent / "data" / "service.log"
USAGE_PREFIX = "usage: devkit"


# A module counts as learner code when it is devkit or its file lies in the work folder
# (a top-level helper of the learner, for example), outside tests/.
def is_work_module(module: ModuleType | None, key: str, folder: Path) -> bool:
    if key.split(".")[0] == "devkit":
        return True
    file = getattr(module, "__file__", None)
    if not isinstance(file, str):
        return False
    path = Path(file).resolve()
    return path.is_relative_to(folder) and not path.is_relative_to(folder / "tests")


# The module is imported as devkit.NAME, the way the package runs, so relative imports
# such as "from .logs import ..." work. Every learner module is dropped first, so each
# call gets fresh work folder code and one Repo class, not a stale copy in a helper.
def load_devkit_module(name: str) -> ModuleType:
    folder = work_dir().resolve()
    if sys.path[:1] != [str(folder)]:
        sys.path.insert(0, str(folder))
    stale = [
        key
        for key, module in list(sys.modules.items())
        if is_work_module(module, key, folder)
    ]
    for key in stale:
        del sys.modules[key]
    importlib.invalidate_caches()
    module = importlib.import_module(f"devkit.{name}")
    expected = folder / "devkit" / f"{name}.py"
    assert Path(str(module.__file__)).resolve() == expected, module.__file__
    return module


# The package is checked through its own entry point, the way an on-call script runs it.
def run_devkit(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "devkit", *args],
        cwd=work_dir(),
        # A PYTHONIOENCODING of the learner such as cp1251 would make the child write
        # bytes that the UTF-8 read below garbles; the other variables stay, colour too.
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )


def assert_output(result: subprocess.CompletedProcess[str], expected: str) -> None:
    assert result.returncode == 0, result.stderr
    assert result.stdout == expected
    assert result.stderr == "", result.stderr


def write_log(folder: Path, name: str, lines: list[str]) -> Path:
    path = folder / name
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
    return path


# A Cyrillic message: some single-byte encodings decode its UTF-8 bytes without an
# error but garble the text, so the tests compare with an explicit UTF-8 read.
def night_log(folder: Path) -> Path:
    return write_log(
        folder,
        "night.log",
        [
            "# night shift",
            "2026-01-06 02:00:01 DEBUG cron tick",
            "2026-01-06 02:00:02 DEBUG cron tick",
            "2026-01-06 02:00:03 DEBUG cron tick",
            "2026-01-06 02:00:04 WARN disk-agent disk usage is 91 percent",
            "2026-01-06 02:00:05 ERROR backup2 copy failed: нет места",
            "2026-01-06 02:00:06 INFO  backup2   retry scheduled",
        ],
    )


def test_levels_subcommand(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert_output(
        run_devkit("levels", str(SAMPLE_LOG)), "DEBUG 0\nINFO 2\nWARN 1\nERROR 5\n"
    )
    assert_output(
        run_devkit("levels", str(night_log(tmp_path))),
        "DEBUG 3\nINFO 1\nWARN 1\nERROR 1\n",
    )
    empty = write_log(tmp_path, "empty.log", [])
    assert_output(
        run_devkit("levels", str(empty)), "DEBUG 0\nINFO 0\nWARN 0\nERROR 0\n"
    )
    # main returns the exit code instead of calling sys.exit, and None means sys.argv.
    cli = load_devkit_module("cli")
    code = cli.main(["levels", str(SAMPLE_LOG)])
    assert type(code) is int and code == 0, code
    assert capsys.readouterr().out == "DEBUG 0\nINFO 2\nWARN 1\nERROR 5\n"
    monkeypatch.setattr(sys, "argv", ["devkit", "levels", str(empty)])
    code = cli.main()
    assert type(code) is int and code == 0, code
    assert capsys.readouterr().out == "DEBUG 0\nINFO 0\nWARN 0\nERROR 0\n"


def test_services_subcommand(tmp_path: Path) -> None:
    assert_output(
        run_devkit("services", str(SAMPLE_LOG)),
        "\n".join(
            [
                "api DEBUG=0 INFO=1 WARN=0 ERROR=3",
                "billing DEBUG=0 INFO=1 WARN=0 ERROR=1",
                "worker DEBUG=0 INFO=0 WARN=1 ERROR=1",
            ]
        )
        + "\n",
    )
    assert_output(
        run_devkit("services", str(night_log(tmp_path))),
        "\n".join(
            [
                "backup2 DEBUG=0 INFO=1 WARN=0 ERROR=1",
                "cron DEBUG=3 INFO=0 WARN=0 ERROR=0",
                "disk-agent DEBUG=0 INFO=0 WARN=1 ERROR=0",
            ]
        )
        + "\n",
    )
    comments_only = write_log(tmp_path, "quiet.log", ["# nothing happened", ""])
    assert_output(run_devkit("services", str(comments_only)), "")


def test_top_subcommand(tmp_path: Path) -> None:
    errors = [("api", 4), ("billing", 2), ("auth", 2), ("worker", 1), ("cron", 1)]
    lines = [
        f"2026-01-07 10:00:{second:02d} ERROR {service} request {second} failed"
        for second, service in enumerate(
            service for service, count in errors for _ in range(count)
        )
    ]
    lines.append("2026-01-07 10:01:00 WARN worker queue is long")
    log = str(write_log(tmp_path, "errors.log", lines))
    # The default limit is 3, equal counts go by service name.
    assert_output(
        run_devkit("top", log, "--level", "ERROR"), "api 4\nauth 2\nbilling 2\n"
    )
    assert_output(
        run_devkit("top", log, "--level", "ERROR", "--limit", "5"),
        "api 4\nauth 2\nbilling 2\ncron 1\nworker 1\n",
    )
    assert_output(run_devkit("top", "--limit", "1", "--level", "ERROR", log), "api 4\n")
    assert_output(run_devkit("top", log, "--level", "WARN"), "worker 1\n")
    assert_output(run_devkit("top", log, "--level", "DEBUG"), "")
    assert_output(
        run_devkit("top", str(SAMPLE_LOG), "--level", "ERROR"),
        "api 3\nbilling 1\nworker 1\n",
    )
    # The limit is an int of at least 1; anything else is a usage error.
    for limit in ("two", "2.5", "0", "-1"):
        result = run_devkit("top", log, "--level", "ERROR", "--limit", limit)
        assert result.returncode == 2, (limit, result.stderr)
        assert result.stderr.startswith(USAGE_PREFIX), (limit, result.stderr)
        assert result.stdout == "", limit


def assert_cannot_read(result: subprocess.CompletedProcess[str], path: str) -> None:
    prefix = f"devkit: cannot read {path}: "
    assert result.returncode == 1, (result.returncode, result.stderr)
    assert result.stdout == "", result.stdout
    assert result.stderr.startswith(prefix), result.stderr
    # One line: the message and the reason, no traceback.
    assert result.stderr.endswith("\n") and result.stderr.count("\n") == 1, (
        result.stderr
    )
    assert result.stderr[len(prefix) :].strip() != "", result.stderr


def test_missing_file_goes_to_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = str(tmp_path / "missing.log")
    for args in (
        ("levels", missing),
        ("services", missing),
        ("top", missing, "--level", "ERROR"),
    ):
        assert_cannot_read(run_devkit(*args), missing)
    assert_cannot_read(run_devkit("levels", str(tmp_path)), str(tmp_path))
    broken = tmp_path / "broken.log"
    broken.write_bytes(b"2026-01-05 09:00:01 INFO api \xff\xfe broken bytes\n")
    assert_cannot_read(run_devkit("services", str(broken)), str(broken))
    cli = load_devkit_module("cli")
    code = cli.main(["levels", missing])
    assert type(code) is int and code == 1, code
    captured = capsys.readouterr()
    assert captured.out == "", captured.out
    assert captured.err.startswith(f"devkit: cannot read {missing}: "), captured.err
    assert issubclass(cli.DevkitError, Exception)
    # raise ... from error keeps the original error as __cause__.
    with pytest.raises(cli.DevkitError) as missing_info:
        cli.read_log(Path(missing))
    assert isinstance(missing_info.value.__cause__, FileNotFoundError)
    # The text after the prefix is the original error, not a fixed phrase.
    assert str(missing_info.value) == (
        f"cannot read {missing}: {missing_info.value.__cause__}"
    )
    with pytest.raises(cli.DevkitError) as broken_info:
        cli.read_log(str(broken))
    assert isinstance(broken_info.value.__cause__, UnicodeDecodeError)
    assert str(broken_info.value) == (
        f"cannot read {broken}: {broken_info.value.__cause__}"
    )
    night = night_log(tmp_path)
    assert cli.read_log(str(night)) == night.read_text(encoding="utf-8")


def test_bad_level_is_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sample = str(SAMPLE_LOG)
    missing = str(tmp_path / "missing.log")
    for args in (
        ("top", sample, "--level", "TRACE"),
        ("top", sample, "--level", "error"),
        ("top", sample, "--level", "WARNING"),
        ("top", sample),
        # The arguments are checked before the file is read.
        ("top", missing, "--level", "TRACE"),
    ):
        result = run_devkit(*args)
        assert result.returncode == 2, (args, result.stderr)
        assert result.stderr.startswith(USAGE_PREFIX), (args, result.stderr)
        assert "--level" in result.stderr, (args, result.stderr)
        assert result.stdout == "", args
    # --limit is an argument too: --limit 0 is refused before the missing file is read.
    zero = run_devkit("top", missing, "--level", "ERROR", "--limit", "0")
    assert zero.returncode == 2, zero.stderr
    assert zero.stderr.startswith(USAGE_PREFIX), zero.stderr
    assert zero.stdout == ""
    # Called directly, main lets the argparse error out as SystemExit(2).
    cli = load_devkit_module("cli")
    with pytest.raises(SystemExit) as direct:
        cli.main(["top", sample, "--level", "TRACE"])
    assert direct.value.code == 2, direct.value.code
    # argparse of Python 3.14+ colors its help when the environment asks for it; the
    # message read by an on-call script must stay plain text.
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("PYTHON_COLORS", "1")
    for args in (("top", sample, "--level", "TRACE"), ("levels",)):
        colored = run_devkit(*args)
        assert colored.returncode == 2, (args, colored.stderr)
        assert colored.stderr.startswith(USAGE_PREFIX), (args, colored.stderr)
        assert "\x1b" not in colored.stderr, (args, colored.stderr)
