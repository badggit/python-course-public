from collections.abc import Callable, Mapping


class ToolError(Exception):
    """A tool call with an unknown name or arguments that do not fit the tool."""


def json_schema(annotation: object) -> dict[str, object]:
    """Return the JSON schema of one parameter annotation.

    str, bool, int and float give {"type": "string"}, "boolean", "integer"
    and "number"; list[X] gives {"type": "array", "items": <schema of X>}.
    Any other annotation raises TypeError.
    """
    raise NotImplementedError


def tool_schema(func: Callable[..., object]) -> dict[str, object]:
    """Describe func as a tool: its name, docstring and arguments.

    The result is {"name", "description", "inputSchema"}; inputSchema is
    {"type": "object", "properties", "required"} with the parameters in
    signature order. A parameter with a default is not required and its
    schema gets "default". A parameter without an annotation, with an
    unsupported one (also a name that is not defined yet), or one that cannot
    be passed by keyword raises TypeError. The return annotation is not used.
    """
    raise NotImplementedError


def fits(annotation: object, value: object) -> bool:
    """True when value fits a supported annotation, as JSON types do.

    A bool fits only bool: in Python True is an int, in JSON it is not a
    number. An int fits float, because JSON has one number type.
    """
    raise NotImplementedError


class ToolRegistry:
    """Tools by name, in registration order, called with checked arguments."""

    def __init__(self) -> None:
        raise NotImplementedError

    def tool[F: Callable[..., object]](self, func: F) -> F:
        """Register func under its name and return func itself.

        The schema is built at once, so a bad parameter raises TypeError here;
        a name that is already registered raises ValueError.
        """
        raise NotImplementedError

    def schemas(self) -> list[dict[str, object]]:
        """The schemas of every registered tool, in registration order."""
        raise NotImplementedError

    def call(self, name: str, arguments: Mapping[str, object]) -> object:
        """Call the tool name with keyword arguments checked against its annotations.

        An unknown name, a missing or unknown argument and a value that does
        not fit its annotation raise ToolError, and then the tool is not
        called. Missing optional arguments get their defaults.
        """
        raise NotImplementedError
