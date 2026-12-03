import json
import logging
import math
import os
import re
import select
import sys
import threading
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, TextIO, cast

import anyio
import anyio.lowlevel
import anyio.to_thread
from mcp import ClientSession
from mcp.client.session import IncomingMessage
from mcp.client.stdio import (
    StdioServerParameters,
    get_default_environment,
    stdio_client,
)
from mcp.types import CallToolResult, PaginatedRequestParams, TextContent

from pckit.keyfile import KEY_SEARCH_PATTERN, redact
from pckit.runner import OutputTail
from pckit.wire import JsonValue

McpReason = Literal[
    "passed", "server-did-not-start", "tool-not-found", "unexpected-result"
]

STDOUT_POLLUTED = "stdout is the MCP channel, log to stderr"
STDERR_TAIL_LINES = 20
_STDERR_TAIL_BYTES = 64 * 1024
_DETAIL_VALUE_CHARS = 300
_DEADLINE_MARGIN_S = 10
_MAX_LIST_PAGES = 1000
# Unbuffered output makes a stray print() reach the pipe at once, so pollution is
# detected during the session instead of at exit; no bytecode keeps work/ clean.
_SERVER_ENV = {"PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"}
_CASE_KEYS = frozenset({"name", "arguments", "expect"})

_KEY_SEARCH_BYTES = re.compile(KEY_SEARCH_PATTERN.pattern.encode("ascii"))
_KEY_OVERLAP_BYTES = 64  # longer than any device key
# A helper that left the killed group may keep the stderr pipe open; its output is
# not waited for longer than this.
_READER_JOIN_S = 5.0
_READ_CHUNK = 64 * 1024

# Runs the real server as its child and, once that child exits for any reason,
# kills the whole process group: the SDK only signals the group when the leader
# outlives its grace period, so a helper left by a cleanly exiting server would
# survive. -I keeps modules in the learner's work folder from shadowing stdlib.
_SUPERVISOR = """
import os, signal, subprocess, sys
try:
    child = subprocess.Popen(sys.argv[1:])
except OSError as error:
    print(f"could not start the server: {error}", file=sys.stderr, flush=True)
    sys.exit(127)
null = os.open(os.devnull, os.O_RDWR)
os.dup2(null, 0)
os.dup2(null, 1)
child.wait()
os.killpg(os.getpgid(0), signal.SIGKILL)
"""


# SDK records can embed raw server stdout (in the arguments or the attached
# exception), which may hold the device key. A filter on each SDK logger runs
# before any handler, local or inherited, sees the record and reduces it to the
# constant message template and the exception type.
class _SdkLogGate(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        template = record.msg if isinstance(record.msg, str) else "(no message)"
        exc_type = record.exc_info[0] if record.exc_info else None
        suffix = f" ({exc_type.__name__})" if exc_type is not None else ""
        record.msg = redact(template) + suffix
        record.args = ()
        record.exc_info = None
        record.exc_text = None
        record.stack_info = None
        return True


_SDK_LOG_GATE = _SdkLogGate()


# Called again before every run: SDK modules imported lazily add loggers later.
def _gate_sdk_loggers() -> None:
    names = [
        name for name in logging.root.manager.loggerDict if name.startswith("mcp.")
    ]
    for name in ["mcp", *names]:
        logger = logging.getLogger(name)
        if _SDK_LOG_GATE not in logger.filters:
            logger.addFilter(_SDK_LOG_GATE)


# The verdict reports unparsable stdout; this keeps logging's last-resort
# handler from also printing it to the learner's terminal.
logging.getLogger("mcp").addHandler(logging.NullHandler())
_gate_sdk_loggers()


@dataclass(frozen=True)
class ExpectText:
    text: str


@dataclass(frozen=True)
class ExpectJson:
    value: JsonValue


@dataclass(frozen=True)
class McpCase:
    name: str
    arguments: dict[str, JsonValue]
    expect: ExpectText | ExpectJson


@dataclass(frozen=True)
class McpVerdict:
    reason: McpReason
    case: str | None
    detail: str


class _NotJson(ValueError):
    pass


def _to_json(value: object) -> JsonValue:
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise _NotJson("non-finite number")
        return value
    if isinstance(value, list | tuple):
        items = cast("Sequence[object]", value)
        return [_to_json(item) for item in items]
    if isinstance(value, dict):
        result: dict[str, JsonValue] = {}
        entries = cast("dict[object, object]", value)
        for key, item in entries.items():
            if not isinstance(key, str):
                raise _NotJson("object key is not a string")
            result[key] = _to_json(item)
        return result
    raise _NotJson(f"unsupported value of type {type(value).__name__}")


# Deep equality that keeps JSON types apart: True is not 1, 1 is not 1.0,
# and null only equals null.
def json_equal(left: JsonValue, right: JsonValue) -> bool:
    if isinstance(left, list):
        return (
            isinstance(right, list)
            and len(left) == len(right)
            and all(json_equal(a, b) for a, b in zip(left, right, strict=True))
        )
    if isinstance(left, dict):
        return (
            isinstance(right, dict)
            and left.keys() == right.keys()
            and all(json_equal(item, right[key]) for key, item in left.items())
        )
    return type(left) is type(right) and left == right


def _case_error(index: int, problem: str) -> ValueError:
    return ValueError(f"cases.json: case {index}: {problem}")


def _parse_expect(index: int, raw: JsonValue) -> ExpectText | ExpectJson:
    if not isinstance(raw, dict) or len(raw) != 1:
        raise _case_error(index, "expect must have exactly one of text or json")
    if "json" in raw:
        return ExpectJson(raw["json"])
    text = raw.get("text")
    if not isinstance(text, str):
        raise _case_error(index, "expect.text must be a string")
    return ExpectText(text)


def _parse_case(index: int, raw: JsonValue) -> McpCase:
    if not isinstance(raw, dict) or raw.keys() != _CASE_KEYS:
        raise _case_error(
            index, "must be an object with exactly name, arguments, expect"
        )
    name = raw["name"]
    arguments = raw["arguments"]
    if not isinstance(name, str) or not name:
        raise _case_error(index, "name must be a non-empty string")
    if not isinstance(arguments, dict):
        raise _case_error(index, "arguments must be an object")
    return McpCase(name, arguments, _parse_expect(index, raw["expect"]))


def load_cases(path: Path) -> list[McpCase]:
    try:
        raw = _to_json(json.loads(path.read_text(encoding="utf-8")))
    except (ValueError, RecursionError) as error:
        raise ValueError(f"cases.json: not valid JSON: {error}") from error
    if not isinstance(raw, list) or not raw:
        raise ValueError("cases.json: must be a non-empty array")
    cases = [_parse_case(index, item) for index, item in enumerate(raw)]
    names = [case.name for case in cases]
    if len(set(names)) != len(names):
        raise ValueError("cases.json: case names must be unique")
    return cases


# Redacts first: cutting first could leave a key fragment the pattern misses.
def _shorten(value: str) -> str:
    value = redact(value)
    if len(value) <= _DETAIL_VALUE_CHARS:
        return value
    return value[:_DETAIL_VALUE_CHARS] + "..."


def _joined_text(result: CallToolResult) -> str:
    return "".join(
        item.text for item in result.content if isinstance(item, TextContent)
    )


def _actual_json(result: CallToolResult) -> JsonValue:
    if result.structured_content is not None:
        return _to_json(result.structured_content)
    return _to_json(json.loads(_joined_text(result)))


# Returns a short "expected / got" description, or None when the result matches.
def _mismatch(expect: ExpectText | ExpectJson, result: CallToolResult) -> str | None:
    if result.is_error:
        return f"the tool returned an error: {_shorten(_joined_text(result).strip())}"
    if isinstance(expect, ExpectText):
        actual_text = _joined_text(result).strip()
        if actual_text == expect.text.strip():
            return None
        return f"expected text {expect.text.strip()!r}, got {_shorten(actual_text)!r}"
    expected = json.dumps(expect.value, ensure_ascii=False)
    try:
        actual = _actual_json(result)
    # Deep nesting from the learner's server hits the recursion limit while parsing.
    except ValueError, RecursionError:
        got = _shorten(_joined_text(result))
        return f"expected JSON {expected}, got non-JSON text {got!r}"
    if json_equal(expect.value, actual):
        return None
    got = _shorten(json.dumps(actual, ensure_ascii=False))
    return f"expected JSON {expected}, got {got}"


@dataclass
class _Progress:
    initialized: bool = False
    stray: list[str] = field(default_factory=lambda: list[str]())


@dataclass(frozen=True)
class _Outcome:
    verdict: McpVerdict
    with_stderr: bool = False


def _did_not_start(detail: str) -> _Outcome:
    return _Outcome(McpVerdict("server-did-not-start", None, detail), with_stderr=True)


def _polluted() -> _Outcome:
    return _did_not_start(
        f"the server wrote non-protocol output to stdout: {STDOUT_POLLUTED}"
    )


async def _tool_names(session: ClientSession) -> list[str]:
    names: list[str] = []
    cursor: str | None = None
    for _ in range(_MAX_LIST_PAGES):
        params = None if cursor is None else PaginatedRequestParams(cursor=cursor)
        page = await session.list_tools(params=params)
        names.extend(tool.name for tool in page.tools)
        cursor = page.next_cursor
        if cursor is None:
            return names
    raise RuntimeError("tools/list did not stop paginating")


async def _run_cases(
    session: ClientSession,
    tool: str,
    cases: Sequence[McpCase],
    call_timeout_s: float,
    stray: list[str],
) -> _Outcome:
    for case in cases:
        result: CallToolResult | None = None
        try:
            with anyio.move_on_after(call_timeout_s):
                result = await session.call_tool(tool, dict(case.arguments))
        except Exception as error:
            return _Outcome(
                McpVerdict("unexpected-result", case.name, f"the call failed: {error}")
            )
        if stray:
            return _polluted()
        if result is None:
            detail = f"no answer within {call_timeout_s:g} s"
            return _Outcome(McpVerdict("unexpected-result", case.name, detail))
        problem = _mismatch(case.expect, result)
        if problem is not None:
            return _Outcome(McpVerdict("unexpected-result", case.name, problem))
    return _Outcome(McpVerdict("passed", None, f"{len(cases)} case(s) passed"))


async def _session(
    params: StdioServerParameters,
    errlog: TextIO,
    tool: str,
    cases: Sequence[McpCase],
    start_timeout_s: float,
    call_timeout_s: float,
    progress: _Progress,
) -> _Outcome:
    stray = progress.stray

    async def on_message(message: IncomingMessage) -> None:
        if isinstance(message, Exception):
            stray.append(type(message).__name__)
        await anyio.lowlevel.checkpoint()

    async with (
        stdio_client(params, errlog=errlog) as (read_stream, write_stream),
        ClientSession(read_stream, write_stream, message_handler=on_message) as session,
    ):
        try:
            with anyio.move_on_after(start_timeout_s) as start_scope:
                await session.initialize()
        except Exception as error:
            return _did_not_start(f"initialize failed: {error}")
        if start_scope.cancelled_caught:
            return _did_not_start(
                f"no answer to initialize within {start_timeout_s:g} s"
            )
        progress.initialized = True
        names = await _tool_names(session)
        if stray:
            return _polluted()
        if tool not in names:
            found = ", ".join(names) if names else "(none)"
            return _Outcome(
                McpVerdict(
                    "tool-not-found", None, f"tool {tool!r} not found; found: {found}"
                )
            )
        return await _run_cases(session, tool, cases, call_timeout_s, stray)


def _stderr_tail(kept: bytes) -> str:
    offset = max(0, len(kept) - _STDERR_TAIL_BYTES)
    # Look a key length earlier and move the cut to the start of a key that
    # straddles it, so the whole key is redacted instead of a tail fragment.
    start = max(0, offset - _KEY_OVERLAP_BYTES)
    data = kept[start:]
    cut = offset - start
    for match in _KEY_SEARCH_BYTES.finditer(data, 0, cut + _KEY_OVERLAP_BYTES):
        if match.start() < cut < match.end():
            cut = match.start()
    text = redact(data[cut:].decode("utf-8", errors="replace"))
    lines = text.splitlines()
    return "\n".join(lines[-STDERR_TAIL_LINES:])


def _with_stderr(outcome: _Outcome, stderr: OutputTail) -> McpVerdict:
    verdict = outcome.verdict
    detail = verdict.detail
    if outcome.with_stderr:
        tail = _stderr_tail(stderr.raw())
        detail = (
            f"{detail}\nserver stderr:\n{tail}"
            if tail
            else f"{detail}\nserver stderr is empty"
        )
    return McpVerdict(verdict.reason, verdict.case, redact(detail))


# The SDK merges this over the variables it inherits itself (PATH, TERM, ...);
# naming every one of them here means no inherited value reaches the server
# unredacted, so the device key never gets into the server's environment.
def _server_env() -> dict[str, str]:
    env = get_default_environment() | _SERVER_ENV
    return {name: redact(value) for name, value in env.items()}


def _server_parameters(command: Sequence[str], cwd: Path) -> StdioServerParameters:
    if not command:
        raise ValueError("the MCP server command is empty")
    executable = sys.executable if command[0] == "python" else command[0]
    return StdioServerParameters(
        command=sys.executable,
        args=["-I", "-c", _SUPERVISOR, executable, *command[1:]],
        env=_server_env(),
        cwd=cwd,
    )


# A plain blocking read could not be interrupted while a detached helper holds the
# write end, so the thread also wakes on stop_fd; stop wins over pending output so
# a helper that never stops writing cannot keep the thread alive.
def _drain_until_stopped(tail: OutputTail, read_fd: int, stop_fd: int) -> None:
    while True:
        ready, _, _ = select.select([read_fd, stop_fd], [], [])
        if stop_fd in ready:
            return
        chunk = os.read(read_fd, _READ_CHUNK)
        if not chunk:
            return
        tail.feed(chunk)


async def _close_stderr_pipe(
    reader: threading.Thread, read_fd: int, stop_read_fd: int, stop_write_fd: int
) -> None:
    with anyio.CancelScope(shield=True):
        with anyio.move_on_after(_READER_JOIN_S):
            await anyio.to_thread.run_sync(reader.join, abandon_on_cancel=True)
        if reader.is_alive():
            os.write(stop_write_fd, b"x")
            # Returns at once: the thread is past select or wakes on stop_fd.
            await anyio.to_thread.run_sync(reader.join)
        # Closed only after the thread is gone, so its fd number is never reused
        # under a running read.
        for fd in (read_fd, stop_read_fd, stop_write_fd):
            os.close(fd)


async def _verify(
    params: StdioServerParameters,
    tool: str,
    cases: Sequence[McpCase],
    start_timeout_s: float,
    call_timeout_s: float,
) -> McpVerdict:
    deadline_s = start_timeout_s + call_timeout_s * len(cases) + _DEADLINE_MARGIN_S
    progress = _Progress()
    stderr = OutputTail(_STDERR_TAIL_BYTES + _KEY_OVERLAP_BYTES)
    # The child writes into a pipe drained by a thread that keeps only the tail, so a
    # server logging nonstop fills neither the memory nor the disk.
    read_fd, write_fd = os.pipe()
    stop_read_fd, stop_write_fd = os.pipe()
    reader = threading.Thread(
        target=_drain_until_stopped,
        args=(stderr, read_fd, stop_read_fd),
        daemon=True,
    )
    reader.start()
    errlog = os.fdopen(write_fd, "w", encoding="utf-8", errors="replace")
    outcome: _Outcome | None = None
    try:
        try:
            with anyio.move_on_after(deadline_s):
                outcome = await _session(
                    params,
                    errlog,
                    tool,
                    cases,
                    start_timeout_s,
                    call_timeout_s,
                    progress,
                )
        except Exception as error:
            if progress.initialized:
                outcome = _Outcome(
                    McpVerdict("unexpected-result", None, f"session failed: {error}")
                )
            else:
                outcome = _did_not_start(f"the server process failed: {error}")
        if outcome is None:
            detail = f"the whole check took longer than {deadline_s:g} s"
            if progress.initialized:
                outcome = _Outcome(McpVerdict("unexpected-result", None, detail))
            else:
                outcome = _did_not_start(detail)
        # Stray stdout explains most failures before or during initialize.
        if progress.stray:
            outcome = _polluted()
    finally:
        errlog.close()
        await _close_stderr_pipe(reader, read_fd, stop_read_fd, stop_write_fd)
    return _with_stderr(outcome, stderr)


def verify_mcp_server(
    command: Sequence[str],
    cwd: Path,
    tool: str,
    cases: Sequence[McpCase],
    start_timeout_s: float,
    call_timeout_s: float = 30,
) -> McpVerdict:
    return anyio.run(
        verify_mcp_server_async,
        command,
        cwd,
        tool,
        cases,
        start_timeout_s,
        call_timeout_s,
    )


async def verify_mcp_server_async(
    command: Sequence[str],
    cwd: Path,
    tool: str,
    cases: Sequence[McpCase],
    start_timeout_s: float,
    call_timeout_s: float = 30,
) -> McpVerdict:
    params = _server_parameters(command, cwd)
    _gate_sdk_loggers()
    return await _verify(params, tool, cases, start_timeout_s, call_timeout_s)
