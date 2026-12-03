from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Repo:
    """One repository of the repositories JSON, immutable after creation."""

    name: str
    language: str
    stars: int
    archived: bool
    topics: tuple[str, ...]

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> Repo:
        """Build a Repo from one object of the repositories JSON.

        A missing key or a value of the wrong type raises ValueError that names
        the key: name and language are non-empty strings, stars an int >= 0
        (not a bool), archived a bool, topics a list of strings that becomes a
        tuple. Extra keys are ignored.
        """
        raise NotImplementedError

    @property
    def is_active(self) -> bool:
        """True when the repository is not archived."""
        raise NotImplementedError


def load_repos(path: str | Path) -> list[Repo]:
    """Read the repositories JSON (UTF-8) and return its repos in file order.

    The top level is an object whose key "repos" is a list of repository
    objects; another shape or a repeated name raises ValueError.
    """
    raise NotImplementedError


def summarize_repos(repos: Iterable[Repo]) -> dict[str, int]:
    """Count the active repositories per language.

    Keys come in alphabetical order; a language without active repositories
    is absent.
    """
    raise NotImplementedError
