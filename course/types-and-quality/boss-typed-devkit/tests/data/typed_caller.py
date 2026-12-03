# pyright: strict
# The pyright test checks this caller together with devkit/report.py: an annotation
# that is too wide (for example "-> object") passes inside report.py but fails here.
# It also pins the field types of the step 6 Repo, which the step 6 tests check only
# at run time.
from collections.abc import Sequence
from pathlib import Path
from typing import assert_type

from devkit.report import LogSource, ServiceReport, build_report, worst_service
from devkit.repos import Repo


class MemorySource:
    def read_text(self) -> str:
        return "2026-01-07 10:00:01 ERROR api upstream returned 502\n"


source: LogSource = MemorySource()
reports: list[ServiceReport] = build_report(source)
from_path: list[ServiceReport] = build_report(Path("service.log"))
first: ServiceReport = reports[0]
level_counts: dict[str, int] = first["counts"]
errors: int = first["counts"]["ERROR"]
total: int = first["total"]
service: str = first["service"]
name: str | None = worst_service(reports)
none_found: str | None = worst_service(())


# Any Sequence must be accepted, so a "list | tuple" parameter fails here.
def worst_of(given: Sequence[ServiceReport]) -> str | None:
    return worst_service(given)


def repo_fields(repo: Repo) -> None:
    assert_type(repo.name, str)
    assert_type(repo.language, str)
    assert_type(repo.stars, int)
    assert_type(repo.archived, bool)
    assert_type(repo.topics, tuple[str, ...])
