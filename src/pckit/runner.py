import contextlib
import errno
import os
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Literal
from xml.parsers import expat

from pckit.course import ExerciseSpec
from pckit.keyfile import KEY_SEARCH_PATTERN, REDACTED, redact
from pckit.testing import WORK_DIR_VARIABLE

CheckReason = Literal[
    "passed", "tests-failed", "work-missing", "timeout", "runner-error"
]

EXERCISE_VARIABLE = "PYCOURSE_EXERCISE"
TAIL_LINES = 60
# Only the end of the output is shown, so chatty output never has to fit in memory.
TAIL_BYTES = 256 * 1024
# Read before the tail start, so a key crossing the boundary is still seen whole.
_KEY_MARGIN = 256
_KEY_BYTES = re.compile(KEY_SEARCH_PATTERN.pattern.encode("ascii"))
_REDACTED_BYTES = REDACTED.encode("ascii")
# Parent settings like PYTEST_ADDOPTS=--collect-only could fake a passing check.
_DROPPED_ENV_PREFIXES = ("PYTEST_",)
# PYTHONSAFEPATH would keep the work folder off sys.path of "python -m" in tests,
# which run the learner's own modules that way. An installed tool (pyright, pytest)
# is run from the work folder as "python -P -m TOOL" instead, so a learner file of
# the same name (pyright.py, say) never stands in for it.
_DROPPED_ENV_NAMES = frozenset(
    {"PYTHONPATH", "PYTHONSAFEPATH", "PY_IGNORE_IMPORTMISMATCH"}
)
_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
_TEMP_PREFIX = ".pycourse-partial-"
_READ_CHUNK = 64 * 1024
# A process that left the killed group may hold the pipe open; its output is not
# waited for longer than this.
_READER_JOIN_S = 5.0
_REPORT_FILE = "report.xml"


# A work folder path component is a symbolic link or not a directory.
class WorkPathError(OSError):
    pass


@dataclass(frozen=True)
class CheckOutcome:
    passed: bool
    reason: CheckReason
    output_tail: str
    # pytest itself could not be started, so the learner's code was never judged.
    environment_error: bool = False


@dataclass(frozen=True)
class JunitCounts:
    tests: int
    problems: int
    skipped: int


def work_dir_of(spec: ExerciseSpec, kit_root: Path) -> Path:
    return kit_root / "work" / spec.workdir


def has_tests(spec: ExerciseSpec) -> bool:
    return (spec.dir / "tests").is_dir()


# Keeps only the last bytes of a stream, so chatty output never has to fit in memory.
class OutputTail:
    def __init__(self, keep_bytes: int = TAIL_BYTES + _KEY_MARGIN) -> None:
        self._keep_bytes = keep_bytes
        self._data = bytearray()
        self._lock = threading.Lock()

    def feed(self, chunk: bytes) -> None:
        with self._lock:
            self._data += chunk
            extra = len(self._data) - self._keep_bytes
            if extra > 0:
                del self._data[:extra]

    def raw(self) -> bytes:
        with self._lock:
            return bytes(self._data)

    def drain(self, stream: IO[bytes]) -> None:
        fd = stream.fileno()
        while chunk := os.read(fd, _READ_CHUNK):
            self.feed(chunk)

    def text(self) -> str:
        data = self.raw()
        return _redacted_tail(data, max(0, len(data) - TAIL_BYTES))


# Counts from pytest's junit report; None when it is missing or unreadable, which
# means the session never finished (for example os._exit in learner code).
def _junit_counts(report: Path) -> JunitCounts | None:
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    suites = 0

    def start(name: str, attributes: dict[str, str]) -> None:
        nonlocal suites
        if name != "testsuite":
            return
        suites += 1
        for field in totals:
            totals[field] += int(attributes.get(field, "0"))

    parser = expat.ParserCreate()
    parser.StartElementHandler = start
    try:
        with report.open("rb") as handle:
            parser.ParseFile(handle)
    except OSError, expat.ExpatError, ValueError:
        return None
    if suites == 0:
        return None
    return JunitCounts(
        tests=totals["tests"],
        problems=totals["failures"] + totals["errors"],
        skipped=totals["skipped"],
    )


# Course tests never skip, so any skip (a module-level pytest.skip in the solution,
# or one raised from a called function) means a check did not run and is not a pass.
def _judge(code: int, report: Path) -> CheckReason:
    reason = _reason_of(code)
    if reason != "passed":
        return reason
    counts = _junit_counts(report)
    if counts is None:
        return "runner-error"
    if counts.problems > 0 or counts.skipped > 0:
        return "tests-failed"
    return "passed" if counts.tests > 0 else "runner-error"


def _pytest_command(spec: ExerciseSpec, report: Path) -> list[str]:
    # -P keeps the current folder off sys.path; the learner folder reaches it only
    # through load_work_module, after the standard library and pytest are imported.
    return [
        sys.executable,
        "-P",
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        "--import-mode=importlib",
        "--rootdir",
        str(spec.dir),
        f"--junitxml={report}",
        str(spec.dir / "tests"),
    ]


def run_pytest_check(
    spec: ExerciseSpec, kit_root: Path, timeout_s: float = 120
) -> CheckOutcome:
    try:
        work = checked_work_dir(spec, kit_root)
    except FileNotFoundError:
        return CheckOutcome(passed=False, reason="work-missing", output_tail="")
    except WorkPathError as error:
        return CheckOutcome(
            passed=False, reason="runner-error", output_tail=redact(str(error))
        )
    if not has_tests(spec):
        return CheckOutcome(
            passed=False,
            reason="runner-error",
            output_tail=f"no tests folder for {spec.id}",
        )
    env = _child_env()
    env[WORK_DIR_VARIABLE] = str(work)
    env[EXERCISE_VARIABLE] = spec.id
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # The child runs in an empty folder, so no learner file can stand in for pytest
    # or its configuration.
    with tempfile.TemporaryDirectory(prefix="pycourse-check-") as scratch:
        report = Path(scratch) / _REPORT_FILE
        try:
            # A new session lets a timeout kill the group, test-started servers too.
            process = subprocess.Popen(
                _pytest_command(spec, report),
                cwd=scratch,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        except OSError as error:
            return CheckOutcome(
                passed=False,
                reason="runner-error",
                output_tail=redact(str(error)),
                environment_error=True,
            )
        tail = OutputTail()
        stream = process.stdout
        if stream is None:
            raise RuntimeError("pytest output pipe is missing")
        # Draining in a thread keeps a full pipe from blocking the child past the
        # timeout; the daemon flag lets a leftover holder of the pipe never block exit.
        reader = threading.Thread(target=tail.drain, args=(stream,), daemon=True)
        reader.start()
        timed_out = False
        try:
            code = process.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_group(process.pid)
            code = process.wait()
        finally:
            _kill_group(process.pid)
            reader.join(_READER_JOIN_S)
            if not reader.is_alive():
                stream.close()
        if timed_out:
            return CheckOutcome(passed=False, reason="timeout", output_tail=tail.text())
        reason = _judge(code, report)
    return CheckOutcome(
        passed=reason == "passed", reason=reason, output_tail=tail.text()
    )


def start_exercise(
    spec: ExerciseSpec, kit_root: Path, from_scaffold: bool
) -> tuple[list[str], list[str]]:
    source = spec.dir / ("scaffold" if from_scaffold else "starter")
    if not source.is_dir():
        if from_scaffold:
            raise ValueError(f"exercise {spec.id} has no scaffold")
        raise FileNotFoundError(f"exercise {spec.id} has no starter folder")
    copied: list[str] = []
    skipped: list[str] = []
    with contextlib.ExitStack() as stack:
        work_fd = _open_work_fd(kit_root, spec.workdir, create=True)
        stack.callback(os.close, work_fd)
        for folder, dirs, files in os.walk(source):
            dirs.sort()
            for name in sorted(files):
                file = Path(folder) / name
                if file.is_symlink() or not file.is_file():
                    continue
                relative = file.relative_to(source)
                # Read fully first, so a failing source never leaves a target behind.
                content = file.read_bytes()
                if _publish_file(work_fd, relative, content):
                    copied.append(relative.as_posix())
                else:
                    skipped.append(relative.as_posix())
    return copied, skipped


# Every component from the kit root down is opened without following links, so a
# symlinked work/, work/<id> or subfolder can never redirect reads or writes.
def checked_work_dir(spec: ExerciseSpec, kit_root: Path) -> Path:
    os.close(_open_work_fd(kit_root, spec.workdir, create=False))
    return work_dir_of(spec, kit_root)


def _open_work_fd(kit_root: Path, workdir: str, create: bool) -> int:
    root_fd = os.open(kit_root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        work_fd = _open_child_dir(root_fd, "work", create)
    finally:
        os.close(root_fd)
    try:
        return _open_child_dir(work_fd, workdir, create)
    finally:
        os.close(work_fd)


def _open_child_dir(parent_fd: int, name: str, create: bool) -> int:
    if create:
        with contextlib.suppress(FileExistsError):
            os.mkdir(name, dir_fd=parent_fd)
    try:
        return os.open(name, _DIR_FLAGS, dir_fd=parent_fd)
    except OSError as error:
        if error.errno in (errno.ELOOP, errno.ENOTDIR):
            raise WorkPathError(
                error.errno, f"{name} in the work folder path is not a real folder"
            ) from error
        raise


# Writes a temp file next to the target and hard-links it into place: the target
# name appears only with full content and an existing learner file is never replaced.
def _publish_file(work_fd: int, relative: Path, content: bytes) -> bool:
    with contextlib.ExitStack() as stack:
        dir_fd = work_fd
        for part in relative.parts[:-1]:
            dir_fd = _open_child_dir(dir_fd, part, create=True)
            stack.callback(os.close, dir_fd)
        name = relative.parts[-1]
        temp_name = f"{_TEMP_PREFIX}{secrets.token_hex(8)}"
        fd = os.open(
            temp_name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o666,
            dir_fd=dir_fd,
        )
        stack.callback(_remove_quietly, temp_name, dir_fd)
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(
                temp_name,
                name,
                src_dir_fd=dir_fd,
                dst_dir_fd=dir_fd,
                follow_symlinks=False,
            )
        except FileExistsError:
            published = False
        else:
            published = True
    return published


def _remove_quietly(name: str, dir_fd: int) -> None:
    with contextlib.suppress(FileNotFoundError):
        os.unlink(name, dir_fd=dir_fd)


def _child_env() -> dict[str, str]:
    return {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(_DROPPED_ENV_PREFIXES) and name not in _DROPPED_ENV_NAMES
    }


def _reason_of(code: int) -> CheckReason:
    if code == 0:
        return "passed"
    if code in (1, 2):
        return "tests-failed"
    return "runner-error"


def _kill_group(pid: int) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pid, signal.SIGKILL)


# Keys are redacted on the raw bytes before any cut, and only keys that reach into
# the shown window are kept as a marker, so no key fragment can leak at the edge.
def _redacted_tail(data: bytes, shown_from: int) -> str:
    pieces: list[bytes] = []
    position = shown_from
    for match in _KEY_BYTES.finditer(data):
        if match.end() <= shown_from:
            continue
        pieces.append(data[position : match.start()])
        pieces.append(_REDACTED_BYTES)
        position = match.end()
    pieces.append(data[position:])
    text = b"".join(pieces).decode("utf-8", errors="replace")
    return redact("\n".join(text.splitlines()[-TAIL_LINES:]))
