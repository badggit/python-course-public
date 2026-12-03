def to_utc(text: str) -> str:
    """Return the same moment as text in UTC, written by datetime.isoformat().

    text is an ISO 8601 timestamp with a UTC offset, for example
    "2026-03-01T10:00:00+02:00" or "2026-03-01T08:00:00Z". A timestamp
    without an offset, or text that is not a timestamp, raises ValueError.
    The input format is the one datetime.fromisoformat() reads.
    """
    raise NotImplementedError
