import tomllib
from pathlib import Path

import pytest
from pckit.testing import load_work_module

SAMPLE_PYPROJECT = Path(__file__).parent / "data" / "pyproject.toml"


def read_entry_points(pyproject_text: str) -> dict[str, str]:
    # Loaded on every call from a test body, so a broken solution.py is a failed test.
    solution = load_work_module()
    result = solution.read_entry_points(pyproject_text)
    assert isinstance(result, dict), type(result)
    return result


def test_reads_project_scripts() -> None:
    text = (
        '[project]\nname = "devkit"\n\n'
        "[project.scripts]\n"
        'devkit = "devkit.cli:main"\n'
        'devkit-server = "devkit.server:main"\n'
    )
    assert read_entry_points(text) == {
        "devkit": "devkit.cli:main",
        "devkit-server": "devkit.server:main",
    }


def test_no_scripts_gives_empty_dict() -> None:
    text = '[project]\nname = "devkit"\nversion = "1.0.0"\n'
    assert read_entry_points(text) == {}


def test_no_project_table_gives_empty_dict() -> None:
    assert read_entry_points("") == {}
    assert read_entry_points('[tool.devkit.server]\ntools = ["log_levels"]\n') == {}


def test_inline_table_and_file_order() -> None:
    # An inline table is the same TOML table; the keys keep the order of the file.
    text = (
        '[project]\nname = "devkit"\n'
        'scripts = { zeta = "devkit.z:main", alpha = "devkit.a:main" }\n'
    )
    assert list(read_entry_points(text).items()) == [
        ("zeta", "devkit.z:main"),
        ("alpha", "devkit.a:main"),
    ]


def test_invalid_toml_raises() -> None:
    # A broken file is an error for the caller, not a project without commands.
    with pytest.raises(tomllib.TOMLDecodeError):
        read_entry_points("[project\nname = devkit\n")


def test_sample_file() -> None:
    text = SAMPLE_PYPROJECT.read_text(encoding="utf-8")
    assert read_entry_points(text) == {
        "devkit": "devkit.cli:main",
        "devkit-server": "devkit.server:main",
    }
