def add_tag(tag: str, tags: list[str] | None = None) -> list[str]:
    """Append the tag to the list and return that list.

    A given list, even an empty one, is extended in place and returned. Without
    a list, every call starts a new list of its own.
    """
    raise NotImplementedError
