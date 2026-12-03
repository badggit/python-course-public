# Word lengths with gather

This continues the mini-editor from the lesson about `asyncio.run` and `gather`: the same word lengths, but
now the tests of the kit check them.

## Task

The file `solution.py` already has the coroutine `word_length(word: str) -> int`. It returns the length of
a word, and before that yields control to the event loop once for each letter in the word, so short
words are ready earlier than long ones. Do not change it.

Write `async def gather_lengths(words: list[str]) -> list[int]`:

- for each word of `words` it calls `word_length` of this module and runs all calls together
  with `asyncio.gather`, not one by one;
- it returns a list of numbers, not of coroutines: the result of `gather` must be awaited with `await`;
- the order of the result is the order of `words`, not the order they are ready;
- for an empty list it returns `[]`.

The tests replace `word_length` with their own version that records the start and the end of each call,
so call exactly `word_length` by name, not a copy of its code.

```python
asyncio.run(gather_lengths(["billing", "api", "auth"]))
# [7, 3, 4]
asyncio.run(gather_lengths([]))
# []
```

## How to check

```sh
uv run pycourse start gather-results
uv run pycourse check gather-results
uv run pycourse hint gather-results
```

`start` creates `work/gather-results/solution.py` with a ready `word_length` and a stub
`gather_lengths`.
