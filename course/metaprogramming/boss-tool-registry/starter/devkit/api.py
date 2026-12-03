from devkit.repos import Repo


class ApiError(Exception):
    """A request to the API that gave no usable JSON answer."""


def fetch_json(url: str, timeout: float) -> object:
    """GET url with the header Accept: application/json and return the parsed JSON.

    An HTTP status of 400 or more (the message has the status), a body that is
    not JSON or shorter than its Content-Length, a connection error, a timeout
    and a URL that is not http or https raise ApiError with raise ... from None:
    the original error, where there is one, stays only in __context__.
    """
    raise NotImplementedError


def fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]:
    """GET {base_url}/repos through fetch_json and build a Repo of every entry.

    A body without a "repos" list of objects raises ApiError; an entry with
    bad fields raises the ValueError of Repo.from_dict, and a name seen twice
    raises ValueError, as in load_repos.
    """
    raise NotImplementedError
