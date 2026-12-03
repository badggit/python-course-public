def count_levels(text: str) -> dict[str, int]:
    """Count the log records of each level in the text.

    The result always has the keys DEBUG, INFO, WARN and ERROR in this order,
    a level without records gives 0. Blank lines, comments and malformed lines
    are not records.
    """
    raise NotImplementedError
