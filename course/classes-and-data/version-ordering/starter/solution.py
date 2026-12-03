class Version:
    """A release version MAJOR.MINOR.PATCH that sorts by its numbers.

    Make it a @dataclass(order=True) with the int fields major, minor and
    patch, in this order.
    """


def parse_version(text: str) -> Version:
    """Parse "MAJOR.MINOR.PATCH" into a Version.

    Whitespace at both ends is ignored. Each part is 1 to 9 digits 0-9.
    Any other text raises ValueError.
    """
    raise NotImplementedError
