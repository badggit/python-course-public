import os
import subprocess
import sys
from types import ModuleType

import pytest
from pckit.testing import load_work_module, work_dir


# The arguments are set before loading, so a module that runs its command at
# import time prints a greeting instead of failing on a missing argument.
def load_greet(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.setattr(sys, "argv", ["greet.py", "imported"])
    return load_work_module("greet.py")


# The module is checked through its own entry points, the way a colleague runs it.
# PYTHONSAFEPATH is dropped: it would hide the work folder from `python -m greet`.
def run_greet(*args: str) -> subprocess.CompletedProcess[str]:
    env = {key: value for key, value in os.environ.items() if key != "PYTHONSAFEPATH"}
    return subprocess.run(
        [sys.executable, *args],
        cwd=work_dir(),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )


def test_greeting_text(monkeypatch: pytest.MonkeyPatch) -> None:
    greet = load_greet(monkeypatch)
    assert greet.greeting("api") == "Hello, api!"
    assert greet.greeting("billing") == "Hello, billing!"


def test_import_prints_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    greet = load_greet(monkeypatch)
    captured = capsys.readouterr()
    assert captured.out == "", f"importing greet.py printed {captured.out!r}"
    assert captured.err == "", f"importing greet.py printed {captured.err!r}"
    assert callable(greet.greeting)


def test_module_run_prints_greeting() -> None:
    for launch in (["-m", "greet"], ["greet.py"]):
        for name in ("api", "billing"):
            result = run_greet(*launch, name)
            assert result.returncode == 0, result.stderr
            assert result.stdout == f"Hello, {name}!\n"
