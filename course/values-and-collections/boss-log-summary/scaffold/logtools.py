def parse_line(line: str) -> tuple[str, str, str, str] | None:
    """Parse one log line into (timestamp, level, service, message).

    The timestamp is "DATE TIME" joined by one space, the message keeps its
    inner spaces. Blank lines, comments and malformed lines give None.
    """
    raise NotImplementedError


def count_levels(text: str) -> dict[str, int]:
    """Count the log records of each level in the text.

    The result always has the keys DEBUG, INFO, WARN and ERROR in this order,
    a level without records gives 0. Blank lines, comments and malformed lines
    are not records.
    """
    raise NotImplementedError


def summarize_by_service(text: str) -> dict[str, dict[str, int]]:
    """Count the log records of each level per service.

    Services come in alphabetical order, only services with at least one
    record appear, and every service has all four levels, 0 included.
    """
    raise NotImplementedError
