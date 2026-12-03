import importlib
import json
import os
import queue
import subprocess
import sys
import threading
import time
import tomllib
from collections import deque
from collections.abc import Generator, Mapping
from contextlib import contextmanager, suppress
from pathlib import Path
from types import ModuleType
from typing import IO, NoReturn, cast

import pytest
from pckit.testing import work_dir

FINAL_TOOLS = ["log_levels", "service_summary", "top_services", "repo_summary"]
# The parameters of each tool signature, and their JSON Schema types.
PARAMETER_TYPES = {
    "log_levels": {"text": "string"},
    "service_summary": {"text": "string"},
    "top_services": {"text": "string", "level": "string", "limit": "integer"},
    "repo_summary": {"repos_json": "string"},
}
REQUIRED_ARGUMENTS = {
    "log_levels": {"text"},
    "service_summary": {"text"},
    "top_services": {"text", "level"},
    "repo_summary": {"repos_json"},
}
# The outputSchema the SDK builds from each return annotation: an object of integers for
# dict[str, int], an object of such objects for service_summary, and a list[str] result
# wrapped in an object with a required "result" array.
INTEGER_MAP: dict[str, object] = {
    "type": "object",
    "additionalProperties": {"type": "integer"},
}
OUTPUT_SHAPES: dict[str, dict[str, object]] = {
    "log_levels": INTEGER_MAP,
    "service_summary": {"type": "object", "additionalProperties": INTEGER_MAP},
    "top_services": {
        "type": "object",
        "properties": {"result": {"type": "array", "items": {"type": "string"}}},
        "required": ["result"],
    },
    "repo_summary": INTEGER_MAP,
}
ENTRY_POINTS = {"devkit": "devkit.cli:main", "devkit-server": "devkit.server:main"}
PROTOCOL_VERSION = "2025-11-25"
# The versions the mcp 2.3.0 client accepts in the answer to initialize
# (mcp_types.version.HANDSHAKE_PROTOCOL_VERSIONS); the tests use the stdlib only.
HANDSHAKE_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
STOP_TIMEOUT_S = 5
READ_TIMEOUT_S = 20
STDERR_TAIL_LINES = 20

# ERROR records: api 3, auth 2, billing 2, search 1; auth and billing tie on the count.
LOG = (
    "2026-01-05 09:00:01 ERROR api upstream timeout\n"
    "2026-01-05 09:00:02 INFO api request served in 12 ms\n"
    "2026-01-05 09:00:03 ERROR billing card declined\n"
    "2026-01-05 09:00:04 ERROR auth token expired\n"
    "2026-01-05 09:00:05 ERROR api handler crashed\n"
    "2026-01-05 09:00:06 WARN search slow query in 900 ms\n"
    "2026-01-05 09:00:07 ERROR auth token expired\r\n"
    "2026-01-05 09:00:08 ERROR billing card declined\n"
    "\n"
    "2026-01-05 09:00:09 ERROR api upstream timeout\n"
    "2026-01-05 09:00:10 ERROR search index missing\n"
    "2026-01-05 09:00:11 DEBUG auth cache warm\n"
    "# 2026-01-05 09:00:12 ERROR api commented out\n"
    "2026-01-05 09:00:13 error api lower-case level\n"
)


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
# call gets fresh work folder code.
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


# Deep equality that keeps JSON types apart: true is not 1, so a counter must be an int.
def strict_equal(actual: object, expected: object) -> bool:
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return False
        left = cast(dict[object, object], actual)
        right = cast(dict[object, object], expected)
        return left.keys() == right.keys() and all(
            strict_equal(left[key], right[key]) for key in right
        )
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return False
        left_items = cast(list[object], actual)
        right_items = cast(list[object], expected)
        return len(left_items) == len(right_items) and all(
            strict_equal(a, b) for a, b in zip(left_items, right_items, strict=True)
        )
    return type(actual) is type(expected) and actual == expected


def read_pyproject() -> dict[str, object]:
    path = work_dir() / "pyproject.toml"
    assert path.is_file(), "work/devkit/pyproject.toml is missing"
    with path.open("rb") as file:
        return tomllib.load(file)


# Walks nested TOML tables, such as [tool.devkit.server], and names the missing one.
def table(data: dict[str, object], *keys: str) -> dict[str, object]:
    current = data
    for depth, key in enumerate(keys, start=1):
        value = current.get(key)
        name = ".".join(keys[:depth])
        assert isinstance(value, dict), (
            f"pyproject.toml has no table [{'.'.join(keys)}]: [{name}] is missing"
        )
        current = cast(dict[str, object], value)
    return current


# A JSON-RPC 2.0 object: a request or a notification (a string method, params an object
# or an array when present) or a response (an id and exactly one of result or error, the
# error an object with an integer code and a string message). A bare JSON value such as
# 12345 is JSON, but not a message.
def is_jsonrpc_message(message: object) -> bool:
    if not isinstance(message, dict):
        return False
    fields = cast(dict[str, object], message)
    if fields.get("jsonrpc") != "2.0":
        return False
    if "method" in fields:
        return is_jsonrpc_call(fields)
    return is_jsonrpc_response(fields)


def is_jsonrpc_call(fields: dict[str, object]) -> bool:
    if not isinstance(fields["method"], str):
        return False
    if "result" in fields or "error" in fields:
        return False
    if "id" in fields and not is_jsonrpc_id(fields["id"]):
        return False
    return "params" not in fields or isinstance(fields["params"], dict | list)


def is_jsonrpc_response(fields: dict[str, object]) -> bool:
    if "id" not in fields or ("result" in fields) == ("error" in fields):
        return False
    if "result" in fields:
        return is_jsonrpc_id(fields["id"])
    # JSON-RPC 2.0 also allows a request with id null (discouraged), and a success
    # answer then echoes null. The course applies a narrower rule for MCP: the ids this
    # client sends are ints, so null is accepted only in an error answer to a request
    # the server could not read.
    if not (is_jsonrpc_id(fields["id"]) or fields["id"] is None):
        return False
    error = fields["error"]
    if not isinstance(error, dict):
        return False
    details = cast(dict[str, object], error)
    return type(details.get("code")) is int and isinstance(details.get("message"), str)


def refuse_constant(name: str) -> object:
    raise ValueError(f"{name} is not a JSON value")


# JSON-RPC ids here are strings or integers. bool is a subclass of int in Python, so
# true would pass isinstance(value, int); a float such as 1.0 is not an integer id.
def is_jsonrpc_id(value: object) -> bool:
    return type(value) is int or isinstance(value, str)


# One JSON-RPC message per line on stdin and stdout (the stdio transport of MCP). Reader
# threads keep both pipes drained, so a chatty stderr cannot block the server, and every
# read waits at most READ_TIMEOUT_S; the same code works on Linux and macOS.
class StdioClient:
    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        self.process = process
        self.lines: queue.Queue[bytes | None] = queue.Queue()
        self.stderr: deque[str] = deque(maxlen=STDERR_TAIL_LINES)
        self.next_id = 0
        self.threads = [
            threading.Thread(target=self._read_stdout, name="stdout", daemon=True),
            threading.Thread(target=self._read_stderr, name="stderr", daemon=True),
        ]
        for thread in self.threads:
            thread.start()

    # Each reader owns its pipe and closes it after EOF: close() from another thread
    # would wait for the lock of the blocked read, for as long as any process (a child
    # the server started, for example) keeps the write end open.
    def _read_stdout(self) -> None:
        with cast(IO[bytes], self.process.stdout) as stdout:
            for line in stdout:
                self.lines.put(line)
        self.lines.put(None)

    def _read_stderr(self) -> None:
        with cast(IO[bytes], self.process.stderr) as stderr:
            for line in stderr:
                self.stderr.append(line.decode("utf-8", errors="replace").rstrip())

    def fail(self, problem: str) -> NoReturn:
        tail = "\n".join(self.stderr) or "(empty)"
        pytest.fail(f"{problem}\nserver stderr:\n{tail}")

    def send(self, message: dict[str, object]) -> None:
        stdin = cast(IO[bytes], self.process.stdin)
        try:
            stdin.write(json.dumps(message).encode("utf-8") + b"\n")
            stdin.flush()
        except OSError as error:
            self.fail(f"cannot write to the server: {error!r}")

    # Each message is one UTF-8 line that ends with LF. json.loads would take bytes in
    # UTF-16 or UTF-32 too and accepts NaN and Infinity, which are not JSON, so the line
    # is decoded first and those constants are refused.
    def parse(self, line: bytes) -> dict[str, object]:
        if not line.endswith(b"\n"):
            self.fail(f"the server wrote a line without the closing LF: {line[:200]!r}")
        try:
            text = line.decode("utf-8")
        except UnicodeDecodeError:
            self.fail(f"the server wrote a line that is not UTF-8: {line[:200]!r}")
        try:
            message: object = json.loads(text, parse_constant=refuse_constant)
        except ValueError:
            self.fail(f"stdout is the MCP channel, but the server wrote {line[:200]!r}")
        if not is_jsonrpc_message(message):
            self.fail(
                "stdout is the MCP channel, but the server wrote a line that is "
                f"not a JSON-RPC message: {line[:200]!r}"
            )
        return cast(dict[str, object], message)

    # Lines the server wrote after the last answer, up to the end of stdout, follow the
    # same rule as the answers themselves.
    def check_rest(self) -> None:
        while True:
            try:
                line = self.lines.get_nowait()
            except queue.Empty:
                return
            if line is None:
                return
            self.parse(line)

    # Messages without the request id (notifications, log messages) are skipped.
    def request(self, method: str, params: dict[str, object]) -> dict[str, object]:
        self.next_id += 1
        request_id = self.next_id
        self.send(
            {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        )
        # One deadline for the whole answer: skipped messages do not extend the wait.
        deadline = time.monotonic() + READ_TIMEOUT_S
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                self.fail(f"no answer to {method} within {READ_TIMEOUT_S} s")
            try:
                line = self.lines.get(timeout=remaining)
            except queue.Empty:
                self.fail(f"no answer to {method} within {READ_TIMEOUT_S} s")
            if line is None:
                self.fail(f"the server closed stdout before it answered {method}")
            answer = self.parse(line)
            # Only a response with the same integer id answers this request: 1.0 == 1
            # and True == 1 in Python, so the type is compared too.
            answer_id = answer.get("id")
            is_response = "method" not in answer
            if not (is_response and type(answer_id) is int and answer_id == request_id):
                continue
            if "error" in answer:
                self.fail(f"{method} failed: {answer['error']}")
            result = answer.get("result")
            assert isinstance(result, dict), f"{method} gave no result object: {answer}"
            return cast(dict[str, object], result)

    def call_tool_result(
        self, name: str, arguments: Mapping[str, object]
    ) -> dict[str, object]:
        return self.request("tools/call", {"name": name, "arguments": dict(arguments)})

    def call_tool(self, name: str, arguments: Mapping[str, object]) -> object:
        result = self.call_tool_result(name, arguments)
        if result.get("isError"):
            self.fail(f"the tool {name} returned an error: {result.get('content')}")
        # The expected value is read from structuredContent only, never from the text
        # part: without a return annotation the SDK sends text and no structuredContent.
        assert isinstance(result.get("structuredContent"), dict), (
            f"{name} gave no structuredContent object: the tool needs its return "
            "annotation"
        )
        return result["structuredContent"]


SERVER_COMMAND = [sys.executable, "-m", "devkit.server"]
# Calls the function an entry point names ("module:function") without arguments, the way
# an installed console script does: argv[1] is the module and argv[2] the function, and
# sys.argv is then set to the bare command name, so a main() that parses sys.argv with
# argparse sees no extra arguments.
ENTRY_POINT_RUNNER = (
    "import importlib, sys\n"
    "module_name, function_name = sys.argv[1], sys.argv[2]\n"
    "sys.argv[:] = ['devkit-server']\n"
    "entry = getattr(importlib.import_module(module_name), function_name)\n"
    "sys.exit(entry())\n"
)


@contextmanager
def mcp_server(command: list[str] = SERVER_COMMAND) -> Generator[StdioClient]:
    process = subprocess.Popen(
        command,
        cwd=work_dir(),
        # Unbuffered, a stray print() reaches the pipe at once; buffered, it could be
        # flushed later into the stderr the SDK puts on file descriptor 1 while serving.
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    client = StdioClient(process)
    finished = False
    stopped = False
    open_pipes: list[str] = []
    try:
        result = client.request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "devkit-tests", "version": "1.0.0"},
            },
        )
        check_initialize_result(client, result)
        client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        yield client
        finished = True
    finally:
        stopped, open_pipes = stop_server(client)
    # Only after a clean run: a second failure must not hide the first one.
    if finished:
        if open_pipes:
            client.fail(
                f"server {' and '.join(open_pipes)}: no EOF within {READ_TIMEOUT_S} s "
                "after the server process ended; a child process it started probably "
                "still holds the write end"
            )
        client.check_rest()
        if not stopped:
            client.fail(
                f"the server did not exit within {STOP_TIMEOUT_S} s after stdin was "
                "closed and was killed; main() must return when server.run() ends"
            )
        # A server that ends normally on the closed stdin exits with 0; a console script
        # turns the return value of main() into the exit code.
        if client.process.returncode != 0:
            client.fail(
                f"the server exited with code {client.process.returncode} after stdin "
                "was closed; a normal end must give 0"
            )


# A partial check of the answer to initialize: protocolVersion is one the mcp 2.3.0
# client accepts, capabilities is an object (its inside is not checked) and serverInfo
# has the name "devkit" from MCPServer("devkit") and a string version. The real client
# validates the whole answer in the MCP cases stage.
def check_initialize_result(client: StdioClient, result: dict[str, object]) -> None:
    version = result.get("protocolVersion")
    if not isinstance(version, str) or version not in HANDSHAKE_PROTOCOL_VERSIONS:
        client.fail(f"initialize gave an unknown protocolVersion: {version!r}")
    if not isinstance(result.get("capabilities"), dict):
        client.fail(f"initialize gave no capabilities object: {result}")
    info = result.get("serverInfo")
    fields = cast(dict[str, object], info) if isinstance(info, dict) else {}
    if fields.get("name") != "devkit" or not isinstance(fields.get("version"), str):
        client.fail(
            'initialize must give serverInfo with name "devkit" (MCPServer("devkit")) '
            f"and a string version: {result}"
        )


# Closing stdin is the normal end of a stdio session: the server exits and writes out
# what it still has. A server that does not exit in time is killed. Returns whether it
# ended by itself and the names of the pipes that gave no EOF within one deadline.
def stop_server(client: StdioClient) -> tuple[bool, list[str]]:
    process = client.process
    if process.stdin is not None:
        # A server that died already has closed its end of the pipe.
        with suppress(OSError):
            process.stdin.close()
    stopped = True
    try:
        process.wait(timeout=STOP_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        stopped = False
        process.kill()
        process.wait(timeout=READ_TIMEOUT_S)
    deadline = time.monotonic() + READ_TIMEOUT_S
    for thread in client.threads:
        thread.join(timeout=max(0.0, deadline - time.monotonic()))
    return stopped, [thread.name for thread in client.threads if thread.is_alive()]


def list_tools(client: StdioClient) -> list[dict[str, object]]:
    tools: list[dict[str, object]] = []
    params: dict[str, object] = {}
    for _ in range(100):
        page = client.request("tools/list", params)
        tools.extend(cast(list[dict[str, object]], page.get("tools", [])))
        cursor = page.get("nextCursor")
        if cursor is None:
            return tools
        params = {"cursor": cursor}
    raise AssertionError("tools/list did not stop paginating")


def test_pyproject_declares_tools() -> None:
    server = table(read_pyproject(), "tool", "devkit", "server")
    assert server.get("tools") == FINAL_TOOLS, (
        f"tools of [tool.devkit.server] must be {FINAL_TOOLS} in this order"
    )


def test_pyproject_has_entry_points() -> None:
    data = read_pyproject()
    project = table(data, "project")
    assert project.get("name") == "devkit"
    assert project.get("version") == "1.0.0"
    assert project.get("requires-python") == ">=3.15"
    scripts = table(data, "project", "scripts")
    assert scripts == ENTRY_POINTS
    # Each entry point names a module and a function that exist.
    assert callable(load_devkit_module("cli").main)
    assert callable(load_devkit_module("server").main)
    # The server entry point must really start the server, not only exist.
    module, function = str(scripts["devkit-server"]).split(":")
    command = [sys.executable, "-c", ENTRY_POINT_RUNNER, module, function]
    with mcp_server(command) as client:
        names = sorted(str(tool.get("name")) for tool in list_tools(client))
    assert names == sorted(FINAL_TOOLS), (
        f"the server started by devkit-server lists {names}"
    )


def test_server_lists_declared_tools() -> None:
    with mcp_server() as client:
        tools = list_tools(client)
    names = sorted(str(tool.get("name")) for tool in tools)
    assert names == sorted(FINAL_TOOLS)
    schemas = {
        str(tool["name"]): cast(dict[str, object], tool.get("inputSchema"))
        for tool in tools
    }
    for name, schema in schemas.items():
        required = cast(list[str], schema.get("required", []))
        assert set(required) == REQUIRED_ARGUMENTS[name], name
        properties = cast(dict[str, object], schema.get("properties", {}))
        assert set(properties) == set(PARAMETER_TYPES[name]), name
        for parameter, json_type in PARAMETER_TYPES[name].items():
            field = cast(dict[str, object], properties[parameter])
            # One plain type: str | int gives anyOf, object gives no type at all.
            assert field.get("type") == json_type, f"{name}.{parameter}: {field}"
            assert "anyOf" not in field, f"{name}.{parameter}: {field}"
    properties = cast(dict[str, object], schemas["top_services"].get("properties"))
    limit = cast(dict[str, object], properties.get("limit"))
    assert strict_equal(limit.get("default"), 3), limit
    # The return annotation gives outputSchema; titles are left out of the comparison.
    for tool in tools:
        name = str(tool["name"])
        output = tool.get("outputSchema")
        assert isinstance(output, dict), (
            f"{name} has no outputSchema: the tool needs its return annotation"
        )
        shape = without_titles(cast(dict[str, object], output))
        assert shape == OUTPUT_SHAPES[name], f"{name} outputSchema: {output}"


def without_titles(value: object) -> object:
    if isinstance(value, dict):
        fields = cast(dict[str, object], value)
        return {
            key: without_titles(item) for key, item in fields.items() if key != "title"
        }
    if isinstance(value, list):
        return [without_titles(item) for item in cast(list[object], value)]
    return value


def test_log_levels_tool() -> None:
    with mcp_server() as client:
        result = client.call_tool("log_levels", {"text": LOG})
    expected = {"DEBUG": 1, "INFO": 1, "WARN": 1, "ERROR": 8}
    assert strict_equal(result, expected), f"expected {expected}, got {result}"


def test_service_summary_tool() -> None:
    with mcp_server() as client:
        result = client.call_tool("service_summary", {"text": LOG})
        empty = client.call_tool("service_summary", {"text": ""})
    expected = {
        "api": {"DEBUG": 0, "INFO": 1, "WARN": 0, "ERROR": 3},
        "auth": {"DEBUG": 1, "INFO": 0, "WARN": 0, "ERROR": 2},
        "billing": {"DEBUG": 0, "INFO": 0, "WARN": 0, "ERROR": 2},
        "search": {"DEBUG": 0, "INFO": 0, "WARN": 1, "ERROR": 1},
    }
    assert strict_equal(result, expected), f"expected {expected}, got {result}"
    assert list(cast(dict[str, object], result)) == ["api", "auth", "billing", "search"]
    assert strict_equal(empty, {}), f"empty text must give {{}}, got {empty}"


def test_top_services_tool_respects_limit() -> None:
    errors = {"text": LOG, "level": "ERROR"}
    with mcp_server() as client:
        one = client.call_tool("top_services", {**errors, "limit": 1})
        two = client.call_tool("top_services", {**errors, "limit": 2})
        default = client.call_tool("top_services", errors)
        many = client.call_tool("top_services", {**errors, "limit": 10})
        warnings = client.call_tool("top_services", {"text": LOG, "level": "WARN"})
    # A list result is wrapped in {"result": ...} on the wire.
    assert one == {"result": ["api"]}
    assert two == {"result": ["api", "auth"]}
    assert default == {"result": ["api", "auth", "billing"]}
    assert many == {"result": ["api", "auth", "billing", "search"]}
    assert warnings == {"result": ["search"]}


def repo(name: str, language: str) -> dict[str, object]:
    return {
        "name": name,
        "language": language,
        "stars": 1,
        "archived": False,
        "topics": [],
    }


# Languages come first seen in reverse order, so the key order shows the sort of
# summarize_repos. A repeated name breaks the load_repos rule, and the SDK turns the
# ValueError of the tool into an answer with isError true.
def test_repo_summary_tool() -> None:
    two = json.dumps({"repos": [repo("log-shipper", "Python"), repo("agent", "Go")]})
    shipper = repo("log-shipper", "Python")
    repeated = json.dumps({"repos": [shipper, {**shipper, "stars": 2}]})
    # JSON true is a bool, not a count: Repo.from_dict must refuse it.
    bool_stars = json.dumps({"repos": [{**shipper, "stars": True}]})
    with mcp_server() as client:
        summary = client.call_tool("repo_summary", {"repos_json": two})
        result = client.call_tool_result("repo_summary", {"repos_json": repeated})
        bad_stars = client.call_tool_result("repo_summary", {"repos_json": bool_stars})
    expected = {"Go": 1, "Python": 1}
    assert strict_equal(summary, expected), f"expected {expected}, got {summary}"
    assert list(cast(dict[str, object], summary)) == ["Go", "Python"], summary
    assert result.get("isError") is True, (
        "repo_summary must fail for two repositories with the same name (the rule of "
        f"load_repos), so the answer must have isError true; got {result}"
    )
    assert bad_stars.get("isError") is True, (
        'repo_summary must fail for a repository with "stars": true (Repo.from_dict '
        f"checks every field), so the answer must have isError true; got {bad_stars}"
    )
    # SDK 2.3.0 coerces the result to the annotation, so {"Go": True} reaches the
    # client as {"Go": 1}. The function itself is called here to see its own values.
    direct: object = load_devkit_module("server").repo_summary(two)
    counters = cast(dict[str, object], direct) if isinstance(direct, dict) else {}
    assert isinstance(direct, dict) and counters == expected, (
        f"repo_summary(...) called directly must return {expected}, got {direct!r}"
    )
    not_int = {key: value for key, value in counters.items() if type(value) is not int}
    assert not not_int, f"repo_summary must return int counters, got {not_int}"
