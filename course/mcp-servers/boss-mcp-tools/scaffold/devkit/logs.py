from collections.abc import Collection, Iterable, Iterator


def parse_line(line: str) -> tuple[str, str, str, str] | None:
    """Parse one log line into (timestamp, level, service, message).

    The timestamp is "DATE TIME" joined by one space, the message keeps its
    inner spaces. Blank lines, comments and malformed lines give None.
    """
    raise NotImplementedError


def iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]:
    """Yield the record of every line that is a record, skipping the rest.

    A generator: it reads the next line only when the next record is asked
    for, so it works on a list of lines, an open file or another generator.
    """
    raise NotImplementedError


def filter_records(
    records: Iterable[tuple[str, str, str, str]],
    *,
    levels: Collection[str] | None = None,
    service: str | None = None,
) -> Iterator[tuple[str, str, str, str]]:
    """Yield the records that match every given filter, in their order.

    Filters are keyword-only. None means no filter; an empty collection of
    levels lets no record through.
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


def top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]:
    """List (service, count) for the services with records of the level.

    Sorted by count from high to low, equal counts by service name from A to
    Z, at most limit entries. A limit below 1 raises ValueError.
    """
    raise NotImplementedError
