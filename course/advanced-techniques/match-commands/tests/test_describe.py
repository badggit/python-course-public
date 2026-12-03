import ast
import inspect

from pckit.testing import load_work_module


def describe(command: list[str]) -> str:
    # Loaded on every call from a test body, so a broken solution.py is a failed test.
    solution = load_work_module()
    words = list(command)
    result = solution.describe(words)
    assert isinstance(result, str), type(result)
    assert words == command, "describe must not change its argument"
    return result


def test_describe_known_command() -> None:
    assert describe(["status"]) == "show status"
    assert describe(["restart", "api"]) == "restart api"
    assert describe(["deploy", "billing"]) == "deploy billing"


def test_specific_pattern_wins() -> None:
    assert describe(["deploy", "api", "--force"]) == "force deploy api"
    assert describe(["deploy", "auth", "--force"]) == "force deploy auth"


def test_deploy_ignores_other_flags() -> None:
    assert describe(["deploy", "api", "--dry-run"]) == "deploy api"
    assert describe(["deploy", "api", "--dry-run", "--force"]) == "deploy api"
    # Only the exact three words get the force answer.
    assert describe(["deploy", "api", "--force", "--dry-run"]) == "deploy api"


def test_empty_and_unknown_commands() -> None:
    assert describe([]) == "empty command"
    assert describe(["rollback", "api"]) == "unknown command: rollback"
    # Known words with the wrong number of arguments are unknown commands too.
    assert describe(["status", "api"]) == "unknown command: status"
    assert describe(["restart"]) == "unknown command: restart"
    assert describe(["deploy"]) == "unknown command: deploy"


def test_describe_uses_match() -> None:
    source = inspect.getsource(load_work_module().describe)
    tree = ast.parse(source)
    assert any(isinstance(node, ast.Match) for node in ast.walk(tree)), (
        "describe should choose the answer with a match statement"
    )
