def bucket_counts(latencies_ms: list[int], size: int) -> dict[int, int]:
    """Count latencies per bucket of the given size in milliseconds.

    The key is the bucket number: with size 100, 0-99 ms is bucket 0 and
    100-199 ms is bucket 1. Buckets without latencies are not in the result.
    """
    raise NotImplementedError
