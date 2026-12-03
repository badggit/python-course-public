import annotationlib
import importlib
import os
import shutil
import subprocess
import sys
import typing
import uuid
from pathlib import Path
from types import ModuleType

from pckit.testing import work_dir

SAMPLE_LOG = Path(__file__).parent / "data" / "service.log"
TYPED_CALLER = Path(__file__).parent / "data" / "typed_caller.py"
LEVELS = ["DEBUG", "INFO", "WARN", "ERROR"]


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


def load_report_module() -> ModuleType:
    return load_devkit_module("report")


# Any object with read_text() is a LogSource: no Path, no file, no base class.
class FakeSource:
    def __init__(self, lines: list[str]) -> None:
        self.text = "".join(f"{line}\n" for line in lines)
        self.calls = 0

    def read_text(self) -> str:
        self.calls += 1
        return self.text


def check_report_types(reports: object) -> None:
    assert type(reports) is list, reports
    for report in reports:
        assert type(report) is dict, report
        assert type(report["service"]) is str, report
        counts = report["counts"]
        assert list(counts) == LEVELS, report
        assert all(type(count) is int for count in counts.values()), report
        assert type(report["total"]) is int, report
        assert report["total"] == sum(counts.values()), report


def counts(debug: int, info: int, warn: int, error: int) -> dict[str, int]:
    return {"DEBUG": debug, "INFO": info, "WARN": warn, "ERROR": error}


def test_build_report_counts_services() -> None:
    report = load_report_module()
    reports = report.build_report(SAMPLE_LOG)
    check_report_types(reports)
    assert reports == [
        {"service": "api", "counts": counts(0, 1, 0, 3), "total": 4},
        {"service": "billing", "counts": counts(0, 1, 0, 1), "total": 2},
        {"service": "worker", "counts": counts(0, 0, 1, 1), "total": 2},
    ]


def test_build_report_accepts_any_source() -> None:
    report = load_report_module()
    assert typing.is_protocol(report.LogSource)
    assert typing.is_typeddict(report.ServiceReport)
    # FORWARDREF still evaluates the names it can resolve, but an unresolved name turns
    # into a ForwardRef, so a counts alias imported only under TYPE_CHECKING does not
    # raise NameError and the key order can still be read.
    annotations = annotationlib.get_annotations(
        report.ServiceReport, format=annotationlib.Format.FORWARDREF
    )
    assert list(annotations) == [
        "service",
        "counts",
        "total",
    ]
    source = FakeSource(
        [
            "# night shift",
            "2026-01-06 02:00:01 DEBUG cron tick",
            "2026-01-06 02:00:02 DEBUG cron tick",
            "2026-01-06 02:00:03 WARN disk-agent disk usage is 91 percent",
            "2026-01-06 02:00:04 ERROR backup2 copy failed: нет места",
            "2026-01-06 02:00:05 INFO  backup2   retry scheduled",
            "2026-01-06 02:00:06 TRACE audit not a level",
        ]
    )
    reports = report.build_report(source)
    assert source.calls == 1
    check_report_types(reports)
    assert reports == [
        {"service": "backup2", "counts": counts(0, 1, 0, 1), "total": 2},
        {"service": "cron", "counts": counts(2, 0, 0, 0), "total": 2},
        {"service": "disk-agent", "counts": counts(0, 0, 1, 0), "total": 1},
    ]
    empty = report.build_report(FakeSource(["# nothing happened", ""]))
    assert type(empty) is list and empty == []


def test_worst_service_breaks_ties_by_name() -> None:
    report = load_report_module()
    lines = [
        "2026-01-07 10:00:01 ERROR billing charge failed",
        "2026-01-07 10:00:02 ERROR api upstream returned 502",
        "2026-01-07 10:00:03 ERROR billing refund failed",
        "2026-01-07 10:00:04 ERROR api upstream returned 503",
        "2026-01-07 10:00:05 WARN cron late by 5 s",
        "2026-01-07 10:00:06 WARN cron late by 9 s",
        "2026-01-07 10:00:07 WARN cron late by 12 s",
    ]
    reports = report.build_report(FakeSource(lines))
    assert report.worst_service(reports) == "api"
    more = report.build_report(
        FakeSource([*lines, "2026-01-07 10:00:08 ERROR billing payout failed"])
    )
    assert report.worst_service(more) == "billing"
    # Any sequence of reports in any order: the tie still goes to the first name.
    unordered = (
        {"service": "zeta", "counts": counts(0, 0, 0, 2), "total": 2},
        {"service": "beta", "counts": counts(5, 0, 0, 1), "total": 6},
        {"service": "alpha", "counts": counts(0, 0, 0, 2), "total": 2},
    )
    worst = report.worst_service(unordered)
    assert type(worst) is str and worst == "alpha"


def test_worst_service_none_without_errors() -> None:
    report = load_report_module()
    reports = report.build_report(
        FakeSource(
            [
                "2026-01-07 10:00:01 WARN cron late by 5 s",
                "2026-01-07 10:00:02 INFO api request served",
            ]
        )
    )
    assert len(reports) == 2
    assert report.worst_service(reports) is None
    assert report.worst_service([]) is None


def run_pyright(cwd: Path, *files: str) -> None:
    # Without node on PATH pyright-python would download Node.js inside the test.
    assert shutil.which("node") is not None, "Node.js is required for this boss"
    # PYRIGHT_PYTHON_* variables of the learner may pick another pyright or Node.js
    # version and download it, so the child gets none of them: pyright-python then runs
    # the bundled pyright with the node found on PATH. The wrapper also asks PyPI for a
    # newer version on every run unless warnings are off.
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("PYRIGHT_PYTHON_")
    }
    env["PYRIGHT_PYTHON_IGNORE_WARNINGS"] = "1"
    # An installed nodejs_wheel would win over the node from PATH checked above.
    env["PYRIGHT_PYTHON_NODEJS_WHEEL"] = "0"
    # -P keeps cwd out of sys.path, so a learner file such as pyright.py in the work
    # folder (or in its copy) never replaces the installed module.
    result = subprocess.run(
        [sys.executable, "-P", "-m", "pyright", *files],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        check=False,
    )
    assert result.returncode == 0, (
        f"pyright exit code {result.returncode}\n{result.stdout}\n{result.stderr}"
    )


# report.py may import any module of the work folder: logtools.py of step 4, a helper
# inside devkit/ or a top-level module of the learner. Tests, caches and hidden folders
# such as .venv are not sources.
def copy_python_sources(source: Path, target: Path) -> None:
    destination = target.resolve()
    for folder, dirnames, filenames in source.walk():
        # Pruned in place, so a big .venv is never even listed.
        dirnames[:] = [
            name
            for name in sorted(dirnames)
            if name != "__pycache__"
            and not name.startswith(".")
            and not (folder == source and name == "tests")
            # tmp_path may lie inside the work folder; never copy the copy into itself.
            and (folder / name).resolve() != destination
        ]
        for name in sorted(filenames):
            if Path(name).suffix in (".py", ".pyi"):
                relative = (folder / name).relative_to(source)
                (target / relative).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(folder / name, target / relative)


def test_pyright_strict_passes(tmp_path: Path) -> None:
    path = work_dir() / "devkit" / "report.py"
    first_line = path.read_text(encoding="utf-8-sig").split("\n")[0]
    assert first_line.strip() == "# pyright: strict", first_line
    # pyright runs from the work folder, so "import devkit..." resolves there.
    run_pyright(work_dir(), "devkit/report.py")
    # The typed caller assigns every result to its declared type, so a too wide
    # annotation such as "-> object" fails here. A file outside the work folder
    # cannot import devkit when pyright takes the kit pyproject.toml as its root, so
    # the package and the caller go to a copy with a config of its own. It only sets
    # Python 3.15: without it pyright 1.1.414 assumes 3.14 and rejects frozendict.
    copy = tmp_path / "typed"
    copy_python_sources(work_dir(), copy)
    # A random name, so a learner file such as typed_caller.py is never overwritten.
    caller = f"_pycourse_typed_caller_{uuid.uuid4().hex}.py"
    assert not (copy / caller).exists(), caller
    shutil.copyfile(TYPED_CALLER, copy / caller)
    (copy / "pyrightconfig.json").write_text(
        '{"pythonVersion": "3.15"}\n', encoding="utf-8"
    )
    run_pyright(copy, "devkit/report.py", caller)
