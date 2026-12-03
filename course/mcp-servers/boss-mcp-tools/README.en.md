# Boss: the first tool

The team's AI assistant can call tools over MCP, but `devkit` so far can only talk to a person at
the terminal. The on-call engineer wants to ask the assistant "how many errors are in this log?"
and get the answer from the same code that counts the levels in `python -m devkit levels FILE`.

This is the twelfth step of the project `devkit`: the module `devkit/server.py` with an MCP server
and its first tool `log_levels`. This step has no pytest tests: the check is done by a real MCP
client, which starts your server and calls the tool.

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
    server.py
    toolspec.py
```

The files of steps 1-11 stay as they were. The new file `devkit/server.py`:

- creates the server `server = MCPServer("devkit")` (`from mcp.server.mcpserver import MCPServer`)
  and starts it in the block `if __name__ == "__main__":` with the call `server.run()`. Without
  arguments `run()` talks over stdio: protocol messages come in through stdin and go out through
  stdout. The server is started with the command `python -m devkit.server` from `work/devkit/`;
- declares the tool `@server.tool() def log_levels(text: str) -> dict[str, int]`. It returns
  `count_levels(text)` from `devkit.logs`: always four keys `DEBUG`, `INFO`, `WARN` and `ERROR`,
  a level without entries gives `0`. Lines that are not entries (empty ones, `#` comments, an
  unknown level, fewer than five fields) are not counted, as in step 1.

The SDK builds the tool description from the code of the function: the tool name is the function
name, the description is its docstring, the argument schema comes from the annotation `text: str`
(an object with the required string field `text`), the result schema (`outputSchema`) comes from
the annotation `-> dict[str, int]`. The response has two parts: `content` with text and
`structuredContent` with the value itself. The return annotation is required: only with it does
the SDK give the tool an `outputSchema` and fill `structuredContent`. In this exercise
`log_levels` returns a plain `dict`; from the annotation `-> dict[str, int]` the SDK builds
`outputSchema` and puts this dictionary into `structuredContent` itself, for example
`{"DEBUG": 0, "INFO": 2, "WARN": 1, "ERROR": 0}`. The wrapper
`{"result": value}` is also a rule of `structuredContent`, and it depends on the annotation: in
mcp 2.3.0 a tool that returns `["abc"]` without a return annotation gives the text `abc` and no
`structuredContent` at all, and with `-> list[str]` it gives the `structuredContent`
`{"result": ["abc"]}`. There are no lists in this step. The check of this step also accepts JSON
from the text part, so it will not notice a forgotten annotation; the step 13 tests will notice
it, because they read only `structuredContent` and `outputSchema`.

The stdout of the server is the protocol channel. While the server works, the SDK points the
stdout descriptor of the process to stderr, and after exit it puts it back. Where the text of
`print()` goes is decided at the moment the buffer of `sys.stdout` is written to the descriptor,
not at the moment of the call. The check starts the server with `PYTHONUNBUFFERED=1`, so every
`print()` is written at once: `print()` at module import, before `server.run()`, goes into the
protocol channel, the client reads it as a broken message, and the check stops there; `print()`
inside a tool goes to stderr, does not break the protocol, but does not get into the tool response
either. With an ordinary pipe without this variable stdout is buffered in blocks, and the picture
is different: a line printed before `server.run()` can go to stderr if the buffer is flushed while
the server works, and a line from a tool can get into stdout at exit, when the descriptor has
already been restored. That is why you write debug output to `sys.stderr` explicitly (`timed` from
step 10 does exactly this): this way it behaves the same however the server is started.

## How to check

```sh
uv run pycourse start boss-mcp-tools
uv run pycourse check boss-mcp-tools
uv run pycourse hint boss-mcp-tools
```

`pycourse check` starts `python -m devkit.server` in `work/devkit/`, goes through the MCP
initialization, looks for `log_levels` in the list of tools and calls it on several logs with the
argument `{"text": "..."}`. Each result is compared with the expected JSON object as a whole: keys,
values and types (`0` and `false` are different values). Among the logs there is a log with all
levels, a log without one of the levels and a log of only empty and unsuitable lines.

The checks of the previous steps `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit`,
`uv run pycourse check boss-api-client`, `uv run pycourse check boss-async-fetch`,
`uv run pycourse check boss-devkit-helpers` and `uv run pycourse check boss-tool-registry` must
pass too.

## Moving on from the previous step

- Stays: `devkit/logs.py` with `count_levels(text: str) -> dict[str, int]` - the tool of this step
  returns its result. The rest is checked by the tests of the previous steps: `logtools.py` with six
  lines of re-export from `devkit.logs`, `devkit/__init__.py` (a docstring), `devkit/cli.py` and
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
  and `@contextmanager def timed(label: str) -> Generator[None]`;
  `devkit/toolspec.py` with `class ToolError(Exception)`,
  `tool_schema(func: Callable[..., object]) -> dict[str, object]` and `class ToolRegistry`.
- New: the file `devkit/server.py` with `server = MCPServer("devkit")`,
  `@server.tool() def log_levels(text: str) -> dict[str, int]` and the start `server.run()` in the
  block `if __name__ == "__main__":`; the start command `python -m devkit.server`.
- Move your project into `work/devkit/` yourself; `pycourse start boss-mcp-tools --scaffold` gives
  a scaffold with stubs only and does not touch your files. `start` adds only the new
  `devkit/server.py`: it already starts an empty server without tools, the rest of your files stay
  as they are.
