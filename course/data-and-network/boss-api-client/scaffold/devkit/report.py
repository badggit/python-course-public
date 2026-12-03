# pyright: strict
from collections.abc import Sequence
from typing import Protocol, TypedDict


class LogSource(Protocol):
    """Anything with read_text() -> str, such as pathlib.Path."""

    def read_text(self) -> str: ...


class ServiceReport(TypedDict):
    """The report of one service: its level counts and their total."""

    service: str
    counts: dict[str, int]
    total: int


def build_report(source: LogSource) -> list[ServiceReport]:
    """Build one report per service of the log text that source.read_text() gives.

    Services come in alphabetical order, counts has DEBUG, INFO, WARN and
    ERROR in this order (0 included), and total is the sum of the counts.
    """
    raise NotImplementedError


def worst_service(reports: Sequence[ServiceReport]) -> str | None:
    """Return the service with the most ERROR records.

    Equal counts go to the name that sorts first; None when no report has an
    ERROR record.
    """
    raise NotImplementedError
