# Boss: repository models

The team needs a summary not only of the logs but also of the repositories: how many live
projects there are in each language.

This is the sixth step of the project `devkit`: the list of repositories from JSON becomes
immutable `Repo` objects, and a summary is computed from them.

## Task

The structure of `work/devkit/` after this step:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    cli.py
    logs.py
    repos.py
```

The files of steps 1-5 stay as they were. The new file `devkit/repos.py` contains:

- `@dataclass(frozen=True) class Repo` with the fields in this order and without default values:
  `name: str`, `language: str`, `stars: int`, `archived: bool`, `topics: tuple[str, ...]`.
  Assigning or deleting a field of a finished object raises `dataclasses.FrozenInstanceError`;
- `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo` - builds a `Repo` from one
  JSON object (any `Mapping` fits, not only `dict`) through `cls(...)`, so
  `TaggedRepo.from_dict(...)` of a subclass `TaggedRepo` returns a `TaggedRepo` object. It checks
  the fields:
  - `name` and `language` are non-empty strings;
  - `stars` is an integer `>= 0`; `True` and `False` are rejected, even though `bool` is a
    subclass of `int`; `7.0` and `"7"` are rejected too;
  - `archived` is a `bool` (`0` and `"false"` are rejected);
  - `topics` is a list (`list`) of strings, in `Repo` it becomes a `tuple` with the same strings
    in the same order; a string, a tuple or a list with a non-string are rejected;
  - extra keys are ignored.

  A missing key or a value that fails the check of its field is a `ValueError` whose message has
  the name of the key as a separate word, for example `missing key 'stars'` or
  `key 'stars' must be an int >= 0`. Do not put the value itself into the message: the `repr` of a
  number longer than 4300 digits (the default limit, `sys.set_int_max_str_digits` or
  `PYTHONINTMAXSTRDIGITS` changes it, and `0` removes it) itself raises a `ValueError` without the
  key name (this is about an existing `int` passed directly to `from_dict`; from a file such a number does not
  come with the default limit, see `load_repos`; after `sys.set_int_max_str_digits(0)`
  `json.loads` returns it and it reaches `from_dict`). The exact text is not checked, only the key
  name;
- `@property is_active(self) -> bool` - `not self.archived`; this is a property, not a method:
  `repo.is_active` without parentheses gives `True` or `False`;
- `load_repos(path: str | Path) -> list[Repo]` - reads JSON in UTF-8 and returns the repositories in
  the order of the file. The top level is an object with the key `"repos"`, whose value is a list
  of repository objects. Another shape (a list at the top level, no key `"repos"`, a list element
  that is not an object) is a `ValueError` with the word `repos` in the message; the shape is
  checked for the whole list before the first record, so `[{}, 1]` and `[1, {}]` both give this
  error; two repositories with the same `name` are a `ValueError` with the word `name`. File read
  errors (`OSError`) and JSON parse errors (`json.JSONDecodeError`) pass as they are. An integer of
  more than 4300 digits in the file does not reach `from_dict`: `json.loads` by default rejects it
  itself with a plain `ValueError` without the word `stars`;
- `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]` - the number of active repositories
  for each language. The keys are in alphabetical order (`sorted` by the string, case-sensitive),
  the values are `int`. A language whose repositories are all archived does not get into the
  summary. Any `Iterable` fits, a generator too.

The file format:

```json
{
  "repos": [
    {
      "name": "log-shipper",
      "language": "Python",
      "stars": 42,
      "archived": false,
      "topics": ["logs", "cli"]
    }
  ]
}
```

For example, if the file has two active repositories in Python, one archived in Python, one
archived in Go and one active each in Rust and TypeScript, `summarize_repos(load_repos(path))`
returns `{"Python": 2, "Rust": 1, "TypeScript": 1}`.

## How to check

```sh
uv run pycourse start boss-repo-models
uv run pycourse check boss-repo-models
uv run pycourse hint boss-repo-models
```

The tests load `work/devkit/devkit/repos.py` and call its functions directly; sample data is in
`tests/data/repos.json` of the exercise. The checks of the previous steps
`uv run pycourse check boss-log-levels`, `uv run pycourse check boss-log-summary`,
`uv run pycourse check boss-log-pipeline`, `uv run pycourse check boss-devkit-package` and
`uv run pycourse check boss-devkit-cli` must pass too.

## Moving on from the previous step

- Stays: `logtools.py` with six lines of re-export from `devkit.logs`, `devkit/__init__.py`
  (a docstring), `devkit/logs.py` with `LEVELS` and the functions of steps 1-3, `devkit/cli.py` with
  `class DevkitError(Exception)`, `read_log(path: str | Path) -> str` and
  `main(argv: list[str] | None = None) -> int`, `devkit/__main__.py` with
  `from devkit.cli import main as main` and `if __name__ == "__main__": raise SystemExit(main())`;
  the subcommands `levels FILE`, `services FILE` and `top FILE --level LEVEL [--limit N]` with the
  same output and exit codes 0, 1 and 2.
- New: the file `devkit/repos.py` with `@dataclass(frozen=True) class Repo` (the fields
  `name: str`, `language: str`, `stars: int`, `archived: bool`, `topics: tuple[str, ...]`),
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `@property is_active(self) -> bool`, `load_repos(path: str | Path) -> list[Repo]` and
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`.
- Move your project into `work/devkit/` yourself; `pycourse start boss-repo-models --scaffold`
  gives a scaffold with stubs only and does not touch your files. `start` adds only the new
  `devkit/repos.py` with stubs, and your other files stay as they are.
