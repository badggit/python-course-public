import functools
import importlib
import sys
from pathlib import Path
from types import ModuleType

import pytest
from pckit.testing import work_dir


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
# call gets fresh work folder code, not a stale copy in a helper.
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


def load_toolspec_module() -> ModuleType:
    return load_devkit_module("toolspec")


# A tool that records every call, so a test can see that a rejected call never ran.
class Recorder:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def rank(self, text: str, level: str, limit: int = 3) -> str:
        self.calls.append({"text": text, "level": level, "limit": limit})
        return f"{level} x{limit}"


def rank_services(text: str, level: str, limit: int = 3) -> list[str]:
    return [text, level, str(limit)]


def test_schema_lists_parameters() -> None:
    toolspec = load_toolspec_module()
    # PYTHONOPTIMIZE=2 strips docstrings, so the test sets its own one.
    rank_services.__doc__ = "Rank the services by the number of records."
    schema = toolspec.tool_schema(rank_services)
    assert schema == {
        "name": "rank_services",
        "description": "Rank the services by the number of records.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "level": {"type": "string"},
                "limit": {"type": "integer", "default": 3},
            },
            "required": ["text", "level"],
        },
    }
    # Properties and required names follow the order of the signature.
    input_schema = schema["inputSchema"]
    assert list(input_schema) == ["type", "properties", "required"]
    assert list(input_schema["properties"]) == ["text", "level", "limit"]
    assert list(schema) == ["name", "description", "inputSchema"]


def test_schema_maps_types() -> None:
    toolspec = load_toolspec_module()

    def configure(
        ratio: float,
        verbose: bool,
        tags: list[str],
        *,
        matrix: list[list[int]],
        note: str = "",
    ) -> None:
        pass

    configure.__doc__ = None
    schema = toolspec.tool_schema(configure)
    assert schema["description"] == ""
    assert schema["inputSchema"] == {
        "type": "object",
        "properties": {
            "ratio": {"type": "number"},
            "verbose": {"type": "boolean"},
            "tags": {"type": "array", "items": {"type": "string"}},
            "matrix": {
                "type": "array",
                "items": {"type": "array", "items": {"type": "integer"}},
            },
            "note": {"type": "string", "default": ""},
        },
        "required": ["ratio", "verbose", "tags", "matrix"],
    }
    # The same mapping is available for one annotation.
    assert toolspec.json_schema(bool) == {"type": "boolean"}
    assert toolspec.json_schema(list[float]) == {
        "type": "array",
        "items": {"type": "number"},
    }


def test_schema_rejects_bad_parameters() -> None:
    toolspec = load_toolspec_module()

    def var_positional(*names: str) -> None:
        pass

    def var_keyword(**options: str) -> None:
        pass

    def positional_only(text: str, /) -> None:
        pass

    def mapping(counts: dict[str, int]) -> None:
        pass

    def optional(name: str | None = None) -> None:
        pass

    for func in (
        lambda text: None,
        var_positional,
        var_keyword,
        positional_only,
        mapping,
        optional,
    ):
        with pytest.raises(TypeError):
            toolspec.tool_schema(func)
    # list[()] and list[int, str] have no single item type.
    for annotation in (dict[str, int], list[()], list[int, str]):
        with pytest.raises(TypeError):
            toolspec.json_schema(annotation)


def test_schema_reads_annotations_late() -> None:
    toolspec = load_toolspec_module()

    # Labels does not exist yet when def runs: annotations are evaluated only when
    # something reads them, and tool_schema reads them after the assignment below.
    def tag_repos(labels: Labels) -> int:
        """Tag the repositories.

        Every label is added once.
        """
        return len(labels)

    tag_repos.__doc__ = (
        "\n    Tag the repositories.\n\n    Every label is added once.\n    "
    )
    Labels = list[str]
    schema = toolspec.tool_schema(tag_repos)
    assert schema["inputSchema"]["properties"] == {
        "labels": {"type": "array", "items": {"type": "string"}}
    }
    # The description is the cleaned docstring, the way inspect.getdoc gives it.
    assert (
        schema["description"] == "Tag the repositories.\n\nEvery label is added once."
    )
    assert Labels is not None


def test_schema_survives_undefined_names() -> None:
    toolspec = load_toolspec_module()

    # Gone is assigned only when defined is true, and it never is, so when
    # tool_schema runs the name is undefined in both annotations.
    def lost(text: Gone) -> None:
        pass

    def returns_lost(text: str) -> Gone:
        return text

    defined = False
    if defined:
        Gone = str
    # An undefined parameter annotation is an unsupported one: TypeError, not NameError.
    with pytest.raises(TypeError):
        toolspec.tool_schema(lost)
    # The return annotation is not part of the schema, so it may stay undefined.
    schema = toolspec.tool_schema(returns_lost)
    assert schema["inputSchema"]["properties"] == {"text": {"type": "string"}}
    registry = toolspec.ToolRegistry()
    registry.tool(returns_lost)
    assert registry.call("returns_lost", {"text": "api"}) == "api"


def test_schema_of_devkit_function() -> None:
    toolspec = load_toolspec_module()
    logs = load_devkit_module("logs")
    schema = toolspec.tool_schema(logs.top_services)
    assert schema["name"] == "top_services"
    assert schema["inputSchema"] == {
        "type": "object",
        "properties": {
            "text": {"type": "string"},
            "level": {"type": "string"},
            "limit": {"type": "integer", "default": 3},
        },
        "required": ["text", "level"],
    }


def test_tool_registers_and_returns_function() -> None:
    toolspec = load_toolspec_module()
    registry = toolspec.ToolRegistry()

    def ping(service: str) -> str:
        return f"pong {service}"

    def echo(text: str, times: int = 1) -> str:
        return text * times

    # The decorator returns the function itself, so it stays callable as before.
    assert registry.tool(ping) is ping
    assert registry.tool(echo) is echo
    assert [schema["name"] for schema in registry.schemas()] == ["ping", "echo"]
    assert registry.schemas()[1] == toolspec.tool_schema(echo)
    assert ping("api") == "pong api"

    # A second tool with the same name is refused and the first one stays.
    def other() -> None:
        pass

    other.__name__ = "ping"
    with pytest.raises(ValueError):
        registry.tool(other)

    # A bad signature fails at registration, and nothing is registered.
    def broken(names: dict[str, int]) -> None:
        pass

    with pytest.raises(TypeError):
        registry.tool(broken)
    assert [schema["name"] for schema in registry.schemas()] == ["ping", "echo"]
    assert registry.call("ping", {"service": "db"}) == "pong db"

    # Another registry has its own tools.
    assert toolspec.ToolRegistry().schemas() == []


def test_call_binds_and_applies_defaults() -> None:
    toolspec = load_toolspec_module()
    registry = toolspec.ToolRegistry()
    recorder = Recorder()
    registry.tool(recorder.rank)
    assert registry.call("rank", {"text": "log", "level": "ERROR"}) == "ERROR x3"
    assert registry.call("rank", {"level": "WARN", "limit": 1, "text": ""}) == "WARN x1"
    assert recorder.calls == [
        {"text": "log", "level": "ERROR", "limit": 3},
        {"text": "", "level": "WARN", "limit": 1},
    ]

    def scale(values: list[float], *, factor: float = 2.0) -> list[float]:
        return [value * factor for value in values]

    registry.tool(scale)
    # JSON has one number type: an int fits a float parameter.
    assert registry.call("scale", {"values": [1, 2.5], "factor": 2}) == [2, 5.0]
    assert registry.call("scale", {"values": []}) == []

    def template(x: str) -> str:
        return x

    seen: list[tuple[tuple[object, ...], dict[str, object]]] = []

    # A decorator with functools.wraps shows the signature of template, so the tool
    # must pass every argument by name, as the schema promises.
    @functools.wraps(template)
    def logged(*args: object, **kwargs: object) -> object:
        seen.append((args, kwargs))
        return kwargs.get("x")

    registry.tool(logged)
    assert registry.call("template", {"x": "api"}) == "api"
    assert seen == [((), {"x": "api"})]


def test_call_rejects_bad_arguments() -> None:
    toolspec = load_toolspec_module()
    registry = toolspec.ToolRegistry()
    recorder = Recorder()
    registry.tool(recorder.rank)

    def tag(labels: list[str]) -> int:
        return len(labels)

    registry.tool(tag)
    bad_calls: list[tuple[str, dict[str, object]]] = [
        ("missing", {}),
        ("rank", {"text": "log"}),
        ("rank", {"text": "log", "level": "ERROR", "colour": "red"}),
        ("rank", {"text": "log", "level": "ERROR", "limit": "3"}),
        ("rank", {"text": "log", "level": "ERROR", "limit": 2.0}),
        ("rank", {"text": None, "level": "ERROR"}),
        ("tag", {"labels": "api"}),
        ("tag", {"labels": ["api", 1]}),
        ("tag", {"labels": ("api",)}),
    ]
    for name, arguments in bad_calls:
        with pytest.raises(toolspec.ToolError):
            registry.call(name, arguments)
    assert recorder.calls == [], "a rejected call must not run the tool"
    # ToolError is its own exception type, not a TypeError from inside a tool.
    assert issubclass(toolspec.ToolError, Exception)
    assert not issubclass(toolspec.ToolError, TypeError)

    def broken(text: str) -> str:
        raise TypeError(f"broken inside on {text}")

    registry.tool(broken)
    # Valid arguments reach the tool, and its own error is not a ToolError.
    with pytest.raises(TypeError, match="broken inside"):
        registry.call("broken", {"text": "log"})


def test_call_rejects_bool_for_integer() -> None:
    toolspec = load_toolspec_module()
    registry = toolspec.ToolRegistry()
    recorder = Recorder()
    registry.tool(recorder.rank)

    def scale(value: float) -> float:
        return value * 2

    def toggle(enabled: bool) -> bool:
        return not enabled

    registry.tool(scale)
    registry.tool(toggle)
    # In Python True is an int (True == 1), in JSON it is not a number.
    for name, arguments in [
        ("rank", {"text": "log", "level": "ERROR", "limit": True}),
        ("scale", {"value": False}),
    ]:
        with pytest.raises(toolspec.ToolError):
            registry.call(name, arguments)
    assert recorder.calls == [], "limit=True must be refused, not passed as 1"
    assert registry.call("toggle", {"enabled": True}) is False
    with pytest.raises(toolspec.ToolError):
        registry.call("toggle", {"enabled": 1})
    # fits is public: the same JSON rules apply to it directly.
    assert toolspec.fits(list[int], [1, 2])
    assert not toolspec.fits(list[int], [1, True])
    assert toolspec.fits(float, 2)
    assert not toolspec.fits(int, False)
