from pathlib import Path
from types import ModuleType

import pytest
from pckit.testing import load_work_module

SAMPLE_CONFIG = Path(__file__).parent / "data" / "service.txt"


def load_solution() -> ModuleType:
    # Loaded in each test body, so a broken solution.py is a failed test, not an error.
    return load_work_module()


def test_reads_port() -> None:
    solution = load_solution()
    port = solution.read_port(str(SAMPLE_CONFIG))
    assert port == 8080
    assert type(port) is int


def test_port_line_with_spaces_and_crlf(tmp_path: Path) -> None:
    solution = load_solution()
    config = tmp_path / "app.conf"
    config.write_bytes(b"name=api\r\n  port=9090  \r\nport=7070\r\n")
    # Spaces at both ends of a line do not matter, and the first port line wins.
    assert solution.read_port(str(config)) == 9090


def test_config_error_is_an_exception() -> None:
    solution = load_solution()
    assert issubclass(solution.ConfigError, Exception)
    # ConfigError is its own error type, not a renamed built-in one.
    assert solution.ConfigError is not Exception
    assert solution.ConfigError.__name__ == "ConfigError"
    assert not issubclass(solution.ConfigError, (OSError, ValueError))


def test_missing_file_raises_config_error(tmp_path: Path) -> None:
    solution = load_solution()
    missing = tmp_path / "missing.conf"
    with pytest.raises(solution.ConfigError) as caught:
        solution.read_port(str(missing))
    assert isinstance(caught.value.__cause__, FileNotFoundError)


def test_directory_raises_config_error(tmp_path: Path) -> None:
    solution = load_solution()
    with pytest.raises(solution.ConfigError) as caught:
        solution.read_port(str(tmp_path))
    assert isinstance(caught.value.__cause__, OSError)


def test_not_utf8_file_raises_config_error(tmp_path: Path) -> None:
    solution = load_solution()
    config = tmp_path / "app.conf"
    config.write_bytes(b"name=\xff\nport=8080\n")
    with pytest.raises(solution.ConfigError) as caught:
        solution.read_port(str(config))
    assert isinstance(caught.value.__cause__, UnicodeDecodeError)


def test_null_byte_in_path_raises_config_error() -> None:
    solution = load_solution()
    with pytest.raises(solution.ConfigError) as caught:
        solution.read_port("app\0.conf")
    assert isinstance(caught.value.__cause__, ValueError)


def test_missing_port_raises_config_error(tmp_path: Path) -> None:
    solution = load_solution()
    config = tmp_path / "app.conf"
    config.write_text("name=api\nhost=127.0.0.1\n", encoding="utf-8")
    with pytest.raises(solution.ConfigError):
        solution.read_port(str(config))


def test_bad_first_port_line_raises_config_error(tmp_path: Path) -> None:
    solution = load_solution()
    config = tmp_path / "app.conf"
    config.write_text("port=80a\nport=8080\n", encoding="utf-8")
    # The first port line decides, so a later good line does not rescue a bad one.
    with pytest.raises(solution.ConfigError) as caught:
        solution.read_port(str(config))
    assert isinstance(caught.value.__cause__, ValueError)


def test_bad_port_raises_config_error(tmp_path: Path) -> None:
    solution = load_solution()
    config = tmp_path / "app.conf"
    config.write_text("name=api\nport=80a\n", encoding="utf-8")
    with pytest.raises(solution.ConfigError) as caught:
        solution.read_port(str(config))
    assert isinstance(caught.value.__cause__, ValueError)
