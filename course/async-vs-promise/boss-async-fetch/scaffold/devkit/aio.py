from collections.abc import Sequence


async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]:
    """Fetch every URL with fetch_json in a thread, at most limit at once.

    Requests start in the order of urls and the results come in that order.
    The first failed request raises its ApiError as is, and no queued request
    starts after it; limit below 1 raises ValueError before any request.
    """
    raise NotImplementedError


def fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]:
    """Run fetch_all in a new event loop with asyncio.run and return its list."""
    raise NotImplementedError
