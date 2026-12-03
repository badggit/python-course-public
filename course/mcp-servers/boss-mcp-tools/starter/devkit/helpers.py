from collections.abc import Callable, Generator
from contextlib import contextmanager


def retry[**P, R](
    times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Call the decorated function up to times times while it raises exceptions.

    Other exceptions go out at once. When every call fails, the error of the
    last call goes out. times below 1 raises ValueError right here, before
    any function is decorated.
    """
    raise NotImplementedError


@contextmanager
def timed(label: str) -> Generator[None]:
    """Write "LABEL took S.SSS s" to stderr when the block ends, also on error."""
    raise NotImplementedError
