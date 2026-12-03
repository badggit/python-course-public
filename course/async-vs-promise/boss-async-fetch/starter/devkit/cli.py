from pathlib import Path


class DevkitError(Exception):
    """An error that the command line reports to the user as "devkit: MESSAGE"."""


def read_log(path: str | Path) -> str:
    """Read the log file as UTF-8 text.

    OSError and UnicodeDecodeError become DevkitError("cannot read PATH:
    REASON"), raised from the original error.
    """
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    """Run the devkit command line and return the exit code.

    Subcommands: levels FILE, services FILE and top FILE --level LEVEL
    [--limit N]. Output goes to stdout with code 0; a DevkitError prints
    "devkit: MESSAGE" to stderr with code 1; argparse reports usage errors
    with code 2. argv None means the arguments of the process.
    """
    raise NotImplementedError
