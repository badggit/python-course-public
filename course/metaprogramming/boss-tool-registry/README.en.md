# Boss: tool registry

Soon the team AI assistant will call `devkit` functions by itself. It needs a description of every
tool: the name, the purpose and the arguments with types. And `devkit` must refuse if the assistant
sent the wrong arguments, even before the function is called.

This is the eleventh step of the project `devkit`: the module `devkit/toolspec.py` with a tool registry. It
reads the signature and the annotations of a function, builds from them a description in the spirit of JSON Schema and checks
the arguments of a call. The MCP SDK and other frameworks that you will meet in the
next module work the same way.

## Task

The structure of `work/devkit/` after this step:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    aio.py
    api.py
    cli.py
    helpers.py
    logs.py
    report.py
    repos.py
    toolspec.py
```

The files of steps 1-10 stay as they were. The new file `devkit/toolspec.py` contains:

- `class ToolError(Exception)` - a call error: an unknown tool name or arguments
  that do not fit the tool. It is a class of its own, not a subclass of `TypeError`;
- `json_schema(annotation: object) -> dict[str, object]` - the schema of one annotation:
  `str` - `{"type": "string"}`, `bool` - `{"type": "boolean"}`, `int` - `{"type": "integer"}`,
  `float` - `{"type": "number"}`, `list[X]` - `{"type": "array", "items": ...}`, where `items`
  holds the schema of `X`, including for a nested `list[list[int]]`. Any other annotation, for example `dict[str, int]`,
  `str | None` or `list[int, str]`, raises `TypeError`;
- `tool_schema(func: Callable[..., object]) -> dict[str, object]` - the description of a function, a dictionary with
  the keys in this order:
  - `"name"` - `func.__name__`;
  - `"description"` - the docstring without the common indentation, as `inspect.getdoc(func)` gives it, or
    `""` if there is no docstring;
  - `"inputSchema"` - `{"type": "object", "properties": {...}, "required": [...]}`. In
    `properties` every parameter in the order of the signature gets the `json_schema` of its annotation, and
    a parameter with a default value also gets the key `"default"` with this value. `required` has
    the names of the parameters without a default value, also in the order of the signature.

  Only parameters of the kinds `POSITIONAL_OR_KEYWORD` and `KEYWORD_ONLY` are supported: they can
  be passed by name. A parameter without an annotation, with an unsupported annotation, and a
  parameter of another kind (`*args`, `**kwargs`, a parameter before `/`) raise `TypeError`. The annotations are read at the moment
  `tool_schema` is called, not at `def`: an annotation can refer to a name that appeared
  after the function was defined. Read the signature with
  `inspect.signature(func, annotation_format=Format.FORWARDREF)` (`Format` from `annotationlib`):
  a name that never appears then becomes a `ForwardRef`, and such a parameter also raises
  `TypeError`, not `NameError`. The return annotation (`-> ...`) is not used, and a missing name
  in it breaks nothing;
- `fits(annotation: object, value: object) -> bool` - whether a value fits a supported
  annotation by the rules of JSON: `bool` fits only `bool` (`True` in Python is an `int`, but in JSON
  it is not a number), `int` fits `float` too (JSON has one type of numbers), `list[X]` accepts only
  a `list` in which every element fits `X`;
- `class ToolRegistry` - the tool registry:
  - `tool[F: Callable[..., object]](self, func: F) -> F` - the decorator `@registry.tool`. It
    builds `tool_schema(func)` at once, so a bad signature raises `TypeError` at registration, and
    then nothing is registered. A second tool with the same `__name__` raises `ValueError`,
    and the first one stays. It returns `func` itself, the function is called as before.
    The notation `[F: Callable[..., object]]` is a type parameter with an upper bound: `F` can
    only be a callable object, and the same `F` for the argument and the result keeps the exact
    signature of the decorated function for pyright;
  - `schemas(self) -> list[dict[str, object]]` - the descriptions of all tools in the order of
    registration. Every registry stores its own tools;
  - `call(self, name: str, arguments: Mapping[str, object]) -> object` - calls the tool with
    keyword arguments and returns its result. Skipped optional arguments
    get the default values. An unknown tool name, a missing required
    argument, an extra argument and a value that does not fit the annotation by `fits` raise
    `ToolError`, and then the tool is not called at all.

```python
registry = ToolRegistry()


@registry.tool
def rank_services(text: str, level: str, limit: int = 3) -> list[str]:
    """Rank the services by the number of records."""
    ...


registry.schemas()[0]["inputSchema"]
# {'type': 'object', 'properties': {'text': {'type': 'string'}, 'level': {'type': 'string'},
#  'limit': {'type': 'integer', 'default': 3}}, 'required': ['text', 'level']}
registry.call("rank_services", {"text": "", "level": "ERROR", "limit": "2"})
# ToolError
```

## How to check

```sh
uv run pycourse start boss-tool-registry
uv run pycourse check boss-tool-registry
uv run pycourse hint boss-tool-registry
```

The tests register their own functions and a method of an object, compare the descriptions as a whole, together with the order of
the keys, and build the description of the real `top_services` from `devkit/logs.py`. For `call` the tests
pass to a tool that records its calls missing, extra and wrongly typed
arguments and check that it is never called.

The checks of the previous steps `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit`,
`uv run pycourse check boss-api-client`, `uv run pycourse check boss-async-fetch` and
`uv run pycourse check boss-devkit-helpers` must pass too.

## Moving on from the previous step

- Stays: `devkit/logs.py` with
  `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]` - the tests
  of this step build its description. The rest is checked by the tests of the previous steps: `logtools.py` with six lines
  of re-export from `devkit.logs`, `devkit/__init__.py` (a docstring), `devkit/cli.py` and
  `devkit/__main__.py` with the subcommands `levels`, `services` and `top`; `devkit/repos.py` with
  `@dataclass(frozen=True) class Repo` and
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` and
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`; `devkit/report.py` with the first
  line `# pyright: strict`; `devkit/api.py` with `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` and
  `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`; `devkit/aio.py` with
  `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` and
  `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]`;
  `devkit/helpers.py` with
  `def retry[**P, R](times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]`
  and `@contextmanager def timed(label: str) -> Generator[None]`.
- New: the file `devkit/toolspec.py` with `class ToolError(Exception)`,
  `json_schema(annotation: object) -> dict[str, object]`,
  `tool_schema(func: Callable[..., object]) -> dict[str, object]`,
  `fits(annotation: object, value: object) -> bool` and `class ToolRegistry` with the methods
  `tool[F: Callable[..., object]](self, func: F) -> F`,
  `schemas(self) -> list[dict[str, object]]` and
  `call(self, name: str, arguments: Mapping[str, object]) -> object`.
- Move your project into `work/devkit/` yourself; `pycourse start boss-tool-registry --scaffold`
  gives a scaffold with stubs only and does not touch your files. `start` adds only the new
  `devkit/toolspec.py` with stubs, the rest of your files stay as they are.
