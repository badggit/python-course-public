def describe(command: list[str]) -> str:
    """Describe a devkit command given as a list of words, using match.

    The most specific pattern must come first: a generic case above it would
    shadow it.
    """
    raise NotImplementedError
