import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pckit.wire import JsonValue

INDEX_FORMAT = 1
INDEX_PATH = Path("course") / "index.json"
KIT_MARKER = "kit.toml"
KIT_ROOT_VARIABLE = "PYCOURSE_KIT_ROOT"

LOCALES = ("ru", "en", "fi")
SOURCE_LOCALE = "ru"

_ID_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_POSITIONAL_ID_PATTERN = re.compile(r"^[a-z]\d+$")
_TOOL_PATTERN = re.compile(r"^[a-z_][a-z0-9_]*$")
_VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")
_MAX_EXERCISE_ID = 64
_MIN_START_TIMEOUT_S = 5
_MAX_START_TIMEOUT_S = 60

_INDEX_KEYS = frozenset({"format", "kitVersion", "modules", "exercises"})
_MODULE_KEYS = frozenset({"id", "boss", "exercises"})
_EXERCISE_KEYS = frozenset(
    {
        "id",
        "module",
        "kind",
        "dir",
        "workdir",
        "boss",
        "hasScaffold",
        "readmes",
        "titles",
        "hints",
        "mcp",
    }
)
_MCP_KEYS = frozenset({"command", "tool", "startTimeoutSeconds"})

ExerciseKind = Literal["pytest", "mcp-server"]


class CourseIndexError(Exception):
    pass


@dataclass(frozen=True)
class McpSection:
    command: list[str]
    tool: str
    start_timeout_s: int


@dataclass(frozen=True)
class ExerciseSpec:
    id: str
    module: str
    kind: ExerciseKind
    # Absolute path of the exercise directory inside the kit root.
    dir: Path
    workdir: str
    boss: bool
    has_scaffold: bool
    readmes: list[str]
    titles: dict[str, str]
    hints: dict[str, list[str]]
    mcp: McpSection | None


def find_kit_root(start: Path, env: Mapping[str, str]) -> Path:
    configured = env.get(KIT_ROOT_VARIABLE, "")
    if configured != "":
        root = Path(configured)
        if not root.is_absolute():
            raise CourseIndexError(f"{KIT_ROOT_VARIABLE} must be an absolute path")
        if not (root / KIT_MARKER).is_file():
            raise CourseIndexError(
                f"{KIT_ROOT_VARIABLE} points to a folder without {KIT_MARKER}"
            )
        return root
    current = start.resolve()
    for candidate in (current, *current.parents):
        if (candidate / KIT_MARKER).is_file():
            return candidate
    raise CourseIndexError(f"no {KIT_MARKER} found here or in any parent folder")


def load_index(kit_root: Path, kit_version: str) -> list[ExerciseSpec]:
    index_file = kit_root / INDEX_PATH
    try:
        raw: JsonValue = json.loads(index_file.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise CourseIndexError(f"{INDEX_PATH.as_posix()} is missing") from error
    except (OSError, UnicodeDecodeError, ValueError, RecursionError) as error:
        raise CourseIndexError(
            f"{INDEX_PATH.as_posix()} cannot be read as JSON"
        ) from error
    index = _strict_object(raw, _INDEX_KEYS, "index")
    index_format = index["format"]
    if (
        not isinstance(index_format, int)
        or isinstance(index_format, bool)
        or index_format != INDEX_FORMAT
    ):
        raise CourseIndexError(f"unsupported index format {index_format!r}")
    version = _text(index["kitVersion"], "kitVersion")
    if _VERSION_PATTERN.fullmatch(version) is None:
        raise CourseIndexError("kitVersion is not x.y.z")
    if version != kit_version:
        raise CourseIndexError(
            f"course index is for kit {version}, but this kit is {kit_version}"
        )
    specs = [
        _parse_exercise(item, kit_root, f"exercises[{position}]")
        for position, item in enumerate(_list(index["exercises"], "exercises"))
    ]
    _check_modules(_list(index["modules"], "modules"), specs)
    return specs


def find_exercise(
    specs: Sequence[ExerciseSpec], exercise_id: str
) -> ExerciseSpec | None:
    for spec in specs:
        if spec.id == exercise_id:
            return spec
    return None


def _parse_exercise(value: JsonValue, kit_root: Path, where: str) -> ExerciseSpec:
    item = _strict_object(value, _EXERCISE_KEYS, where)
    exercise_id = _id(item["id"], f"{where}.id", max_length=_MAX_EXERCISE_ID)
    module = _id(item["module"], f"{where}.module")
    kind: ExerciseKind
    match item["kind"]:
        case "pytest":
            kind = "pytest"
        case "mcp-server":
            kind = "mcp-server"
        case _:
            raise CourseIndexError(f"{where}.kind must be pytest or mcp-server")
    relative_dir = _text(item["dir"], f"{where}.dir")
    # The directory is derived, never free-form: a crafted index cannot leave course/.
    if relative_dir != f"course/{module}/{exercise_id}":
        raise CourseIndexError(f"{where}.dir must be course/{module}/{exercise_id}")
    mcp_value = item["mcp"]
    mcp = None if mcp_value is None else _parse_mcp(mcp_value, f"{where}.mcp")
    if (kind == "mcp-server") != (mcp is not None):
        raise CourseIndexError(
            f"{where}.mcp must be set exactly for mcp-server exercises"
        )
    return ExerciseSpec(
        id=exercise_id,
        module=module,
        kind=kind,
        dir=kit_root / "course" / module / exercise_id,
        workdir=_id(item["workdir"], f"{where}.workdir"),
        boss=_flag(item["boss"], f"{where}.boss"),
        has_scaffold=_flag(item["hasScaffold"], f"{where}.hasScaffold"),
        readmes=_parse_readmes(item["readmes"], f"{where}.readmes"),
        titles=_parse_titles(item["titles"], f"{where}.titles"),
        hints=_parse_hints(item["hints"], f"{where}.hints"),
        mcp=mcp,
    )


def _parse_mcp(value: JsonValue, where: str) -> McpSection:
    item = _strict_object(value, _MCP_KEYS, where)
    command = [
        _text(part, f"{where}.command") for part in _list(item["command"], where)
    ]
    if not command:
        raise CourseIndexError(f"{where}.command must not be empty")
    tool = _text(item["tool"], f"{where}.tool")
    if _TOOL_PATTERN.fullmatch(tool) is None:
        raise CourseIndexError(f"{where}.tool is not a valid tool name")
    timeout = item["startTimeoutSeconds"]
    if (
        not isinstance(timeout, int)
        or isinstance(timeout, bool)
        or not _MIN_START_TIMEOUT_S <= timeout <= _MAX_START_TIMEOUT_S
    ):
        raise CourseIndexError(
            f"{where}.startTimeoutSeconds must be an integer from "
            f"{_MIN_START_TIMEOUT_S} to {_MAX_START_TIMEOUT_S}"
        )
    return McpSection(command=command, tool=tool, start_timeout_s=timeout)


def _parse_readmes(value: JsonValue, where: str) -> list[str]:
    readmes = [_locale(item, where) for item in _list(value, where)]
    if not readmes:
        raise CourseIndexError(f"{where} must not be empty")
    return readmes


def _parse_titles(value: JsonValue, where: str) -> dict[str, str]:
    item = _localized_object(value, where)
    return {locale: _text(text, f"{where}.{locale}") for locale, text in item.items()}


def _parse_hints(value: JsonValue, where: str) -> dict[str, list[str]]:
    item = _localized_object(value, where)
    return {
        locale: [
            _text(hint, f"{where}.{locale}")
            for hint in _list(hints, f"{where}.{locale}")
        ]
        for locale, hints in item.items()
    }


def _check_modules(modules: list[JsonValue], specs: list[ExerciseSpec]) -> None:
    by_id = {spec.id: spec for spec in specs}
    if len(by_id) != len(specs):
        raise CourseIndexError("exercise ids are not unique")
    listed: list[str] = []
    module_ids: set[str] = set()
    for position, value in enumerate(modules):
        where = f"modules[{position}]"
        item = _strict_object(value, _MODULE_KEYS, where)
        module_id = _id(item["id"], f"{where}.id")
        if module_id in module_ids:
            raise CourseIndexError(f"{where}.id is repeated")
        module_ids.add(module_id)
        exercise_ids = [
            _id(entry, f"{where}.exercises", max_length=_MAX_EXERCISE_ID)
            for entry in _list(item["exercises"], f"{where}.exercises")
        ]
        if not exercise_ids:
            raise CourseIndexError(f"{where}.exercises must not be empty")
        for exercise_id in exercise_ids:
            spec = by_id.get(exercise_id)
            if spec is None or spec.module != module_id:
                raise CourseIndexError(f"{where} lists unknown exercise {exercise_id}")
        boss = item["boss"]
        boss_id = None if boss is None else _id(boss, f"{where}.boss")
        if boss_id is not None and boss_id not in exercise_ids:
            raise CourseIndexError(f"{where}.boss is not one of its exercises")
        for exercise_id in exercise_ids:
            if by_id[exercise_id].boss != (exercise_id == boss_id):
                raise CourseIndexError(
                    f"exercise {exercise_id} boss flag does not match {where}.boss"
                )
        listed.extend(exercise_ids)
    # The order is the course order, so it is compared as is, not sorted.
    if listed != [spec.id for spec in specs]:
        raise CourseIndexError(
            "modules and exercises do not list the same exercise ids in the same order"
        )


def _strict_object(
    value: JsonValue, keys: frozenset[str], where: str
) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        raise CourseIndexError(f"{where} must be an object")
    if value.keys() != keys:
        raise CourseIndexError(f"{where} must have exactly the keys {sorted(keys)}")
    return value


def _localized_object(value: JsonValue, where: str) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        raise CourseIndexError(f"{where} must be an object")
    for key in value:
        _locale(key, where)
    if SOURCE_LOCALE not in value:
        raise CourseIndexError(f"{where} must have {SOURCE_LOCALE}")
    return value


def _list(value: JsonValue, where: str) -> list[JsonValue]:
    if not isinstance(value, list):
        raise CourseIndexError(f"{where} must be a list")
    return value


def _text(value: JsonValue, where: str) -> str:
    if not isinstance(value, str) or value == "":
        raise CourseIndexError(f"{where} must be a non-empty string")
    return value


def _flag(value: JsonValue, where: str) -> bool:
    if not isinstance(value, bool):
        raise CourseIndexError(f"{where} must be true or false")
    return value


def _locale(value: JsonValue, where: str) -> str:
    if value not in LOCALES:
        raise CourseIndexError(f"{where} has an unknown locale")
    return str(value)


def _id(value: JsonValue, where: str, max_length: int | None = None) -> str:
    text = _text(value, where)
    if (
        _ID_PATTERN.fullmatch(text) is None
        or _POSITIONAL_ID_PATTERN.fullmatch(text) is not None
    ):
        raise CourseIndexError(f"{where} is not a valid id")
    if max_length is not None and len(text) > max_length:
        raise CourseIndexError(f"{where} is longer than {max_length} characters")
    return text
