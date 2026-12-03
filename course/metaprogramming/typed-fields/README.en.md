# Typed fields

The assistant will send records for devkit, and the type of every field must be checked right on
the write, not three functions later. This is a small model in the spirit of an ORM: the fields are descriptors, and every
subclass of the model gets into the registry by itself.

## Task

In the file `solution.py` write:

- `class Field` - a field descriptor:
  - `Field(kind)` stores the type in `field.kind`, and the attribute name that the class gave it in `field.name`;
  - the write `obj.attr = value` checks `isinstance(value, kind)` and raises `TypeError` if
    the type is wrong. `bool` fits only `Field(bool)`: `True` does not fit `Field(int)` and
    `Field(float)`. `int` does not fit `Field(float)`, like any other type;
  - the value is stored in the object itself: after the write `vars(obj)` contains it under the field name;
  - reading through an object gives the value, reading through the class, `Repo.stars`, gives the `Field` object itself;
- `class Model` - the base for models:
  - `class Repo(Model, table="repos")` puts `Repo` into the registry under the name `repos`. Without
    `table` the name is the class name in lower case: `class Service(Model)` gives `service`. A second
    class with the same table name raises `ValueError`, and the first one stays in the registry;
  - `Repo.fields` is a tuple of the names of the `Field` fields from the class body in the order of declaration;
  - a field cannot have the name of an attribute of `Model` itself, for example `fields` or `as_dict`:
    such a subclass raises `ValueError` and does not get into the registry. A special name like
    `__qualname__` is refused by Python itself, with `TypeError`, before `__init_subclass__`;
  - a `Field` that already has a name cannot be bound under another name: `a = b = Field(int)` or a
    field of another class under a new name raises `ValueError` in `__set_name__`, and such a
    subclass does not get into the registry either. Binding it again under the same name is allowed;
  - `Repo(name="devkit", stars=5)` takes only keyword arguments, exactly one for
    each field. An extra or missing argument raises `TypeError`;
  - `repo.as_dict()` returns a dictionary where the key is the field name and the value is its value, in
    the order of `fields`;
- `model_for(table: str) -> type[Model]` returns the model from the registry or raises `KeyError`.

```python
class Repo(Model, table="repos"):
    name = Field(str)
    stars = Field(int)


repo = Repo(name="devkit", stars=5)
try:
    repo.stars = True
except TypeError:
    print("refused")
print(vars(repo))  # {'name': 'devkit', 'stars': 5}
print(model_for("repos") is Repo)  # True
```

## How to check

```sh
uv run pycourse start typed-fields
uv run pycourse check typed-fields
uv run pycourse hint typed-fields
```

`start` creates `work/typed-fields/solution.py` with stubs.
