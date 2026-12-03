import asyncio


async def word_length(word: str) -> int:
    # A longer word takes more turns of the event loop, so it finishes later.
    for _ in range(len(word)):
        await asyncio.sleep(0)
    return len(word)


async def gather_lengths(words: list[str]) -> list[int]:
    """Return the lengths of the words, computed together with asyncio.gather.

    The result keeps the order of words, not the order in which the lengths
    are ready.
    """
    raise NotImplementedError
