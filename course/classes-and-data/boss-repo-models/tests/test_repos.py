import dataclasses
import importlib
import inspect
import json
import re
import sys
from pathlib import Path
from types import MappingProxyType, ModuleType

import pytest
from pckit.testing import work_dir

SAMPLE_REPOS = Path(__file__).parent / "data" / "repos.json"
FIELDS = ["name", "language", "stars", "archived", "topics"]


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


def load_repos_module() -> ModuleType:
    return load_devkit_module("repos")


def repo_data(**changes: object) -> dict[str, object]:
    data: dict[str, object] = {
        "name": "log-shipper",
        "language": "Python",
        "stars": 42,
        "archived": False,
        "topics": ["logs", "cli"],
    }
    data.update(changes)
    return data


def write_json(folder: Path, document: object) -> Path:
    path = folder / "repos.json"
    path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    return path


# The message must name the key, as a word of its own.
def key_pattern(key: str) -> str:
    return rf"\b{re.escape(key)}\b"


def test_load_repos_reads_fields(tmp_path: Path) -> None:
    repos = load_repos_module()
    assert dataclasses.is_dataclass(repos.Repo)
    fields = dataclasses.fields(repos.Repo)
    assert [field.name for field in fields] == FIELDS
    for field in fields:
        assert field.default is dataclasses.MISSING, field
        assert field.default_factory is dataclasses.MISSING, field
    loaded = repos.load_repos(str(SAMPLE_REPOS))
    assert type(loaded) is list
    assert [repo.name for repo in loaded] == [
        "alert-router",
        "log-shipper",
        "old-poller",
        "metrics-agent",
        "legacy-cron",
        "status-board",
    ]
    # The extra "description" key of alert-router is ignored.
    assert loaded[0] == repos.Repo("alert-router", "Rust", 7, False, ("alerts",))
    metrics = loaded[3]
    # Annotations are not compared here: the step 7 pyright test checks them with
    # assert_type in its typed caller. The loaded values must have the field types.
    assert type(metrics.name) is str and type(metrics.language) is str
    assert metrics.language == "Python"
    assert type(metrics.stars) is int and metrics.stars == 15
    assert metrics.archived is False
    assert type(metrics.topics) is tuple and metrics.topics == ("metrics", "агент")
    assert all(type(topic) is str for topic in metrics.topics)
    assert loaded[2].topics == ()
    assert loaded[4].archived is True
    assert repos.load_repos(SAMPLE_REPOS) == loaded
    duplicate = write_json(tmp_path, {"repos": [repo_data(), repo_data(stars=1)]})
    with pytest.raises(ValueError, match=key_pattern("name")):
        repos.load_repos(duplicate)
    # A non-object anywhere in the list is a shape error, before or after a bad object.
    shapes: list[object] = [
        [repo_data()],
        {"items": [repo_data()]},
        {"repos": [1]},
        {"repos": [{}, 1]},
        {"repos": [1, {}]},
        {"repos": {}},
    ]
    for document in shapes:
        with pytest.raises(ValueError, match=key_pattern("repos")):
            repos.load_repos(write_json(tmp_path, document))
    # Read and parse errors are not repository errors: they pass through as they are.
    with pytest.raises(FileNotFoundError):
        repos.load_repos(tmp_path / "missing.json")
    broken = tmp_path / "broken.json"
    broken.write_text('{"repos": [', encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        repos.load_repos(broken)


def test_repo_is_frozen() -> None:
    repos = load_repos_module()
    topics = ["logs", "cli"]
    repo = repos.Repo.from_dict(repo_data(topics=topics))
    with pytest.raises(dataclasses.FrozenInstanceError):
        repo.stars = 43
    with pytest.raises(dataclasses.FrozenInstanceError):
        del repo.name
    # The tuple is a copy: changing the source list does not change the repo.
    topics.append("extra")
    assert repo.topics == ("logs", "cli")
    same = repos.Repo.from_dict(repo_data())
    assert repo == same and hash(repo) == hash(same)


class Label(str):
    def __str__(self) -> str:
        return f"label:{super().__str__()}"


def test_from_dict_rejects_missing_key() -> None:
    repos = load_repos_module()
    built = repos.Repo.from_dict(MappingProxyType(repo_data(homepage="none")))
    assert built == repos.Repo("log-shipper", "Python", 42, False, ("logs", "cli"))
    # A classmethod builds through cls: a subclass gets an object of the subclass.
    subclass = type("TaggedRepo", (repos.Repo,), {})
    tagged = subclass.from_dict(repo_data())
    assert type(tagged) is subclass, type(tagged)
    # Checked topics are kept as they are, even a str subclass with its own __str__.
    special = Label("alerts")
    kept = repos.Repo.from_dict(repo_data(topics=["logs", special]))
    assert kept.topics[1] is special, kept.topics
    for key in FIELDS:
        data = repo_data()
        del data[key]
        with pytest.raises(ValueError, match=key_pattern(key)):
            repos.Repo.from_dict(data)


# bool is a subclass of int, so True passes isinstance(value, int); the same test
# covers the other wrong types of each key.
def test_from_dict_rejects_bool_stars() -> None:
    repos = load_repos_module()
    for stars in (True, False):
        with pytest.raises(ValueError, match=key_pattern("stars")):
            repos.Repo.from_dict(repo_data(stars=stars))
    wrong_values: list[tuple[str, object]] = [
        ("stars", "7"),
        ("stars", 7.0),
        ("stars", -1),
        ("stars", None),
        ("archived", "false"),
        ("archived", 0),
        ("topics", "logs"),
        ("topics", ("logs",)),
        ("topics", ["logs", 1]),
        ("name", ""),
        ("name", 5),
        ("language", None),
        ("language", ""),
        # repr of such an int raises its own ValueError (the 4300 digit limit), which
        # does not name the key.
        ("stars", -(10**5000)),
        ("topics", [10**5000]),
    ]
    for key, value in wrong_values:
        with pytest.raises(ValueError, match=key_pattern(key)):
            repos.Repo.from_dict(repo_data(**{key: value}))
    assert repos.Repo.from_dict(repo_data(stars=0)).stars == 0


def test_archived_repos_are_not_counted(tmp_path: Path) -> None:
    repos = load_repos_module()
    loaded = repos.load_repos(SAMPLE_REPOS)
    # The summary comes first, so a failure shows which archived repos were counted.
    summary = repos.summarize_repos(loaded)
    assert summary == {"Python": 2, "Rust": 1, "TypeScript": 1}
    assert "Go" not in summary
    # A plain method would be a bound method here, and a bound method is truthy.
    assert isinstance(inspect.getattr_static(repos.Repo, "is_active"), property)
    for repo in loaded:
        assert repo.is_active is (not repo.archived), repo.name
    archived_only = write_json(
        tmp_path,
        {"repos": [repo_data(archived=True), repo_data(name="b", archived=True)]},
    )
    assert repos.summarize_repos(repos.load_repos(archived_only)) == {}


def test_summary_sorted_by_language() -> None:
    repos = load_repos_module()
    # Plain str order: upper case comes before lower case, so "Zig" < "go".
    languages = ["Rust", "Python", "go", "Go", "Python", "C", "Zig", "Rust", "Python"]
    active = (
        repos.Repo(f"repo-{index}", language, index, False, ())
        for index, language in enumerate(languages)
    )
    summary = repos.summarize_repos(active)
    assert list(summary) == ["C", "Go", "Python", "Rust", "Zig", "go"]
    assert summary == {"C": 1, "Go": 1, "Python": 3, "Rust": 2, "Zig": 1, "go": 1}
    assert all(type(count) is int for count in summary.values()), summary
    assert repos.summarize_repos([]) == {}
