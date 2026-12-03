def summary_line(level: str, count: int) -> str:
    """Return a summary such as "ERROR: 3 lines" or "ERROR: 1 line"."""
    return level + ": " + count + " lines"
