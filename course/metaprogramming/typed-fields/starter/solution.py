class Field:
    """A typed attribute of a Model: every write checks the type of the value."""

    def __init__(self, kind: type) -> None:
        raise NotImplementedError

    def __set_name__(self, owner: type, name: str) -> None:
        """Remember the attribute name the class gave this field.

        A Field that already has another name (a = b = Field(int)) raises ValueError.
        """
        raise NotImplementedError

    def __get__(self, obj: object | None, objtype: type | None = None) -> object:
        """The value of this field in obj; the field itself when read from the class."""
        raise NotImplementedError

    def __set__(self, obj: object, value: object) -> None:
        """Store value in obj, or raise TypeError when it is not of the field kind."""
        raise NotImplementedError


class Model:
    """A record with typed fields; every subclass is registered under its table."""

    fields: tuple[str, ...]

    def __init_subclass__(cls, table: str | None = None, **kwargs: object) -> None:
        """Register the subclass and collect the names of its fields in order.

        A field named like an attribute of Model (fields, as_dict) raises ValueError.
        """
        raise NotImplementedError

    def __init__(self, /, **values: object) -> None:
        """Set every field from values; unknown or missing fields raise TypeError."""
        raise NotImplementedError

    def as_dict(self) -> dict[str, object]:
        """The field values in the order the class declares the fields."""
        raise NotImplementedError


def model_for(table: str) -> type[Model]:
    """The Model subclass registered under table; KeyError when there is none."""
    raise NotImplementedError
