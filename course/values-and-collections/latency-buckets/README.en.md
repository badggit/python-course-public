# Latency buckets

This continues the mini-editor of the lesson on division: there you found the bucket number of one
latency, and here you count how many latencies landed in each bucket.

## Task

In the file `solution.py` write the function
`bucket_counts(latencies_ms: list[int], size: int) -> dict[int, int]`. It gets a list of
latencies in milliseconds (integers, not less than zero) and the bucket width `size` (an integer,
greater than zero) and returns a dictionary: the key is the bucket number, the value is how many
latencies landed in it.

- The bucket number of the latency `ms` is `ms // size`: with `size = 100` latencies of 0-99 ms land
  in bucket `0`, and 100-199 ms in bucket `1`.
- Buckets without latencies are not in the dictionary.
- An empty list gives an empty dictionary `{}`.
- Both keys and values are `int`. The function does not change the original list.
- The order of the keys is not checked: the dictionaries are compared with `==`.

```python
bucket_counts([12, 40, 120], 100)
# {0: 2, 1: 1}
bucket_counts([99, 150, 199], 100)
# {0: 1, 1: 2}
bucket_counts([], 100)
# {}
```

## How to check

```sh
uv run pycourse start latency-buckets
uv run pycourse check latency-buckets
uv run pycourse hint latency-buckets
```

`start` creates `work/latency-buckets/solution.py` with a stub.
