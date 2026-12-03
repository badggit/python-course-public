from types import ModuleType

import pytest
from pckit.testing import load_work_module


# Loaded on every call from a test body, so a broken solution.py is a failed test and
# every test gets a fresh registry of models.
def load_solution() -> ModuleType:
    return load_work_module()


def test_field_accepts_right_type() -> None:
    solution = load_solution()

    class Repo(solution.Model, table="repos"):
        name = solution.Field(str)
        stars = solution.Field(int)

    repo = Repo(name="devkit", stars=5)
    assert repo.name == "devkit"
    assert repo.stars == 5
    repo.stars = 6
    assert repo.stars == 6
    assert repo.as_dict() == {"name": "devkit", "stars": 6}


def test_field_rejects_wrong_type() -> None:
    solution = load_solution()

    class Service(solution.Model):
        name = solution.Field(str)
        port = solution.Field(int)
        enabled = solution.Field(bool)
        load = solution.Field(float)

    service = Service(name="api", port=8000, enabled=True, load=0.5)
    for field, value in [
        ("port", "8000"),
        ("port", True),
        ("port", 8000.0),
        ("name", None),
        ("enabled", 1),
        ("load", "high"),
        ("load", 1),
        ("load", False),
    ]:
        with pytest.raises(TypeError):
            setattr(service, field, value)
    # A refused write keeps the old value.
    assert service.as_dict() == {
        "name": "api",
        "port": 8000,
        "enabled": True,
        "load": 0.5,
    }
    with pytest.raises(TypeError):
        Service(name="api", port="8000", enabled=True, load=0.5)


def test_instances_keep_own_values() -> None:
    solution = load_solution()

    class Repo(solution.Model):
        name = solution.Field(str)
        stars = solution.Field(int)

    first = Repo(name="api", stars=5)
    second = Repo(name="web", stars=7)
    assert (first.name, first.stars) == ("api", 5)
    assert (second.name, second.stars) == ("web", 7)
    first.stars = 9
    assert second.stars == 7
    # The value lives in the object itself, under the name of the field.
    assert vars(first) == {"name": "api", "stars": 9}


def test_class_access_gives_field() -> None:
    solution = load_solution()

    class Repo(solution.Model):
        name = solution.Field(str)

    assert isinstance(Repo.name, solution.Field)
    assert Repo.name.name == "name"
    assert Repo.name.kind is str


def test_fields_keep_declared_order() -> None:
    solution = load_solution()

    class Release(solution.Model):
        version = solution.Field(str)
        build = solution.Field(int)
        notes = "not a field"
        stable = solution.Field(bool)

        def label(self) -> str:
            return f"{self.version}+{self.build}"

    assert Release.fields == ("version", "build", "stable")
    release = Release(stable=False, build=3, version="1.2")
    assert release.as_dict() == {"version": "1.2", "build": 3, "stable": False}
    assert list(release.as_dict()) == ["version", "build", "stable"]
    assert release.label() == "1.2+3"


def test_init_checks_keywords() -> None:
    solution = load_solution()

    class Repo(solution.Model):
        name = solution.Field(str)
        stars = solution.Field(int)

    with pytest.raises(TypeError):
        Repo(name="api")
    with pytest.raises(TypeError):
        Repo(name="api", stars=1, forks=2)
    with pytest.raises(TypeError):
        Repo("api", 1)

    # self is only the first positional parameter, so a field may be called self.
    class Row(solution.Model):
        self = solution.Field(str)

    assert Row(self="value").as_dict() == {"self": "value"}


def test_subclasses_are_registered() -> None:
    solution = load_solution()

    class Repo(solution.Model, table="repos"):
        name = solution.Field(str)

    class Service(solution.Model):
        name = solution.Field(str)

    assert solution.model_for("repos") is Repo
    # Without the table keyword the table is the class name in lower case.
    assert solution.model_for("service") is Service
    with pytest.raises(KeyError):
        solution.model_for("Repo")
    with pytest.raises(ValueError):

        class Other(solution.Model, table="repos"):
            name = solution.Field(str)

    assert solution.model_for("repos") is Repo
    # A field may not hide the attributes of Model itself.
    for taken in ("fields", "as_dict"):
        with pytest.raises(ValueError):
            type(f"Bad{taken}", (solution.Model,), {taken: solution.Field(str)})
    with pytest.raises(KeyError):
        solution.model_for("badfields")
    # One Field for two names would keep only the last name.
    shared = solution.Field(int)
    with pytest.raises(ValueError):
        type("Pair", (solution.Model,), {"a": shared, "b": shared})
    with pytest.raises(KeyError):
        solution.model_for("pair")

    class First(solution.Model):
        a = solution.Field(int)

    row = First(a=1)
    with pytest.raises(ValueError):
        type("Second", (solution.Model,), {"b": vars(First)["a"]})
    assert row.a == 1
    with pytest.raises(KeyError):
        solution.model_for("second")
