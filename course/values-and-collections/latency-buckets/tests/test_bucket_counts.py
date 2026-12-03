from pckit.testing import load_work_module


def bucket_counts(latencies_ms: list[int], size: int) -> dict[int, int]:
    # Loaded on every call from a test body, so a broken solution.py is a failed test.
    solution = load_work_module()
    result = solution.bucket_counts(latencies_ms, size)
    assert isinstance(result, dict), type(result)
    # 1.0 == 1 in Python, so keys and counts are checked to be int.
    for key, count in result.items():
        assert type(key) is int, result
        assert type(count) is int, result
    return result


def test_bucket_counts_basic() -> None:
    assert bucket_counts([12, 40, 120], 100) == {0: 2, 1: 1}
    assert bucket_counts([4, 14, 24, 34], 10) == {0: 1, 1: 1, 2: 1, 3: 1}


def test_bucket_uses_floor_division() -> None:
    # 99 ms is still bucket 0 and 150 ms is still bucket 1 for size 100.
    assert bucket_counts([99, 150, 199], 100) == {0: 1, 1: 2}
    assert bucket_counts([250], 100) == {2: 1}
    assert bucket_counts([49, 50, 75], 50) == {0: 1, 1: 2}
    # A large int stays exact with //, while ms / size goes through float.
    assert bucket_counts([2**53 + 1], 1) == {2**53 + 1: 1}


def test_bucket_edges() -> None:
    # A bucket starts exactly at a multiple of the size.
    assert bucket_counts([0, 100, 200], 100) == {0: 1, 1: 1, 2: 1}
    assert bucket_counts([7], 1) == {7: 1}


def test_empty_buckets_are_skipped() -> None:
    assert bucket_counts([10, 520], 100) == {0: 1, 5: 1}


def test_no_latencies_gives_empty_dict() -> None:
    assert bucket_counts([], 100) == {}


def test_input_list_is_unchanged() -> None:
    latencies = [310, 20, 150]
    bucket_counts(latencies, 100)
    assert latencies == [310, 20, 150]
