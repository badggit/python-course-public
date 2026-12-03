def read_entry_points(pyproject_text: str) -> dict[str, str]:
    """Return the commands of [project.scripts] of a pyproject.toml text.

    Keys are command names, values are "module:function" strings, in the
    order of the file. A text without the table gives an empty dict.
    """
    raise NotImplementedError
