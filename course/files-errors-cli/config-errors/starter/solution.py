class ConfigError(Exception):
    """A config file that cannot give a port."""


def read_port(path: str) -> int:
    """Return the port from the first "port=NNNN" line of the config file.

    A file that cannot be read or decoded, a file without a port line and a
    port that is not a whole number all raise ConfigError. When a read, decode
    or int() failure causes it, chain it with "from error".
    """
    raise NotImplementedError
