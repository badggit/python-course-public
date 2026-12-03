# Boss: the whole kit

The team assistant already counts log levels through `log_levels`. Now the on-call engineer wants
to hand the team `devkit` as a whole: one project described in `pyproject.toml`, two start
commands and a server where the assistant can use all the tools - levels, a summary by service,
the noisiest services and a summary of the repositories.

This is the thirteenth and last step of the project `devkit`: the file `pyproject.toml`, the function
`main()` in `devkit/server.py` and three more server tools.

## Task

The structure of `work/devkit/` after this step:

```text
work/devkit/
  pyproject.toml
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

The files of steps 1-11 stay as they were. The root of `work/devkit/` already has a
`pyproject.toml` with the table `[project]`. Finish this file, you write the TOML yourself:

- `[project]` - the required fields `name = "devkit"`, `version = "1.0.0"` and
  `requires-python = ">=3.15"`, as in the provided file; you may add other metadata (for example,
  `description`);
- `[project.scripts]` - exactly two entry points: the command `devkit` calls `main` from
  `devkit.cli`, the command `devkit-server` calls `main` from `devkit.server`; the value of each
  entry is a string of the form `"module:function"`;
- `[tool.devkit.server]` - the key `tools`, a list of strings with the names of the server tools
  in exactly this order: `log_levels`, `service_summary`, `top_services`, `repo_summary`.

Declaring entry points is not the same as installing commands. In npm, `node_modules/.bin` holds
the commands of locally installed dependencies, and you run them through `npm run` or `npm exec`;
a plain `npm install` in the root of a package does not put the commands from `bin` of this
package itself there. In Python the package installer creates the commands: it puts them into the
scripts folder of the environment, for example `.venv/bin`, and they run by name only when this
folder is in `PATH` (for example, after the environment is activated). In this step you do not
need to install anything: the check itself calls the Python function named in `devkit-server`.
With this `pyproject.toml` the command `uv run devkit-server` does not work: without
`[build-system]` uv does not install the project as a package and creates no commands. To run
`devkit-server` in another environment, you need to install the package itself and the MCP SDK
(`mcp`) there, otherwise there is no command or the server import fails.

One more effect: `uv run` inside `work/devkit/` now finds this `pyproject.toml` and creates a
new empty environment there without the dependencies of the kit. So the commands of earlier
steps from `work/devkit/` go through `uv run --project ../..` (the environment of the kit), and
run the commands `uv run pycourse ...` from the kit root.

In `devkit/server.py` these are added to the tool `log_levels` of step 12:

- `def main() -> None` - starts the server with the call `server.run()` (stdio). The block
  `if __name__ == "__main__":` may call `main()` or `server.run()`;
- `@server.tool() def service_summary(text: str) -> dict[str, dict[str, int]]` - returns
  `summarize_by_service(text)` from `devkit.logs`: the services in alphabetical order, each with
  four levels;
- `@server.tool() def top_services(text: str, level: str, limit: int = 3) -> list[str]` - the
  names of at most `limit` services with the largest number of entries of level `level`, in the
  order of `top_services(text, level, limit)` from `devkit.logs` (more entries come first, ties in
  alphabetical order), without the numbers. The argument `limit` may be left out, then it is 3;
- `@server.tool() def repo_summary(repos_json: str) -> dict[str, int]` - `repos_json` is a string
  with the JSON text of an object `{"repos": [...]}` in the format of step 6 (not the object
  itself). The tool parses it, builds a `Repo` for each entry by the rules of `load_repos` and
  returns `summarize_repos(...)`: the number of active repositories per language, the languages in
  alphabetical order. If all repositories are archived, the result is an empty object `{}`. A
  repeated name, as in `load_repos`, raises `ValueError`: the SDK turns it into a tool answer with
  `isError: true`.

How the results reach the client: `dict[str, int]` and `dict[str, dict[str, int]]` as a plain JSON
object, while the list of `top_services` is wrapped by the SDK into an object `{"result": [...]}`,
for example `{"result": ["api", "auth"]}`. The SDK builds the argument schemas from the
annotations: for `top_services`, `text` and `level` are required, and `limit` has the default
value 3 in the schema.

## How to check

```sh
uv run pycourse start boss-devkit-final
uv run pycourse check boss-devkit-final
uv run pycourse hint boss-devkit-final
```

The check has two stages. First pytest: the tests read `pyproject.toml` through `tomllib`, start
`python -m devkit.server` in `work/devkit/` as a separate process and talk to it over stdio
themselves, without the SDK: each JSON-RPC message is one line of JSON. They go through the MCP
initialization, ask for the list of tools and call `log_levels`, `service_summary`,
`top_services` with different `limit` and `repo_summary`. For `repo_summary` the tests check the
order of the keys for two active repositories and the answer with `isError` for a repeated name
and for `"stars": true`; the handling of archived repositories is checked by the MCP cases of the
second stage. One more start goes through the entry point `devkit-server`: the test takes the
string `"devkit.server:main"` from `pyproject.toml`, calls this function without arguments in a
separate process and waits for the answer to the initialization, so `main()` must start the
server. The tests read `structuredContent` - the result after the SDK has processed it - and
compare the counters together with the JSON type. With the annotation `-> dict[str, int]` the SDK
(mcp 2.3.0) converts the values itself: `{"x": True}` gives `{"x": 1}` in `structuredContent`, but
`true` in the text part of the answer. Each read of an answer waits at most 20 seconds, and the
tests always stop the server process themselves. If after the server exits its stdout or stderr
do not close within 20 seconds (a child process started by the server keeps them open), the test
fails. Any line in stdout that is not a JSON-RPC message is an error: the stdout of the server
stays the protocol channel. Then, if the tests passed, a real MCP client calls `repo_summary` on
several lists of repositories and compares the result with the expected JSON object as a whole.

The checks of the earlier steps `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit`,
`uv run pycourse check boss-api-client`, `uv run pycourse check boss-async-fetch`,
`uv run pycourse check boss-devkit-helpers`, `uv run pycourse check boss-tool-registry` and
`uv run pycourse check boss-mcp-tools` must pass too.

## Moving on from the previous step

- Stays: `devkit/server.py` with `server = MCPServer("devkit")` and
  `@server.tool() def log_levels(text: str) -> dict[str, int]`; `devkit/logs.py` with
  `count_levels(text: str) -> dict[str, int]`,
  `summarize_by_service(text: str) -> dict[str, dict[str, int]]` and
  `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]`;
  `devkit/repos.py` with `@dataclass(frozen=True) class Repo` and
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` and
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`; `devkit/cli.py` with
  `main(argv: list[str] | None = None) -> int` - the entry point `devkit` points to it.
  The rest is checked by the tests of the earlier steps: `logtools.py` with six re-export lines
  from `devkit.logs`, `devkit/__init__.py` (a docstring), `devkit/__main__.py` with the
  subcommands `levels`, `services` and `top`; `devkit/report.py` with the first line
  `# pyright: strict`; `devkit/api.py` with `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` and
  `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`; `devkit/aio.py` with
  `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` and
  `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]`;
  `devkit/helpers.py` with
  `def retry[**P, R](times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]`
  and `@contextmanager def timed(label: str) -> Generator[None]`;
  `devkit/toolspec.py` with `class ToolError(Exception)`,
  `tool_schema(func: Callable[..., object]) -> dict[str, object]` and `class ToolRegistry`.
- New: the file `pyproject.toml` with the tables `[project]`, `[project.scripts]` and
  `[tool.devkit.server]` (the content is above); in `devkit/server.py` - `def main() -> None`,
  `@server.tool() def service_summary(text: str) -> dict[str, dict[str, int]]`,
  `@server.tool() def top_services(text: str, level: str, limit: int = 3) -> list[str]` and
  `@server.tool() def repo_summary(repos_json: str) -> dict[str, int]`. In the `structuredContent`
  of the answer `top_services` comes as `{"result": [...]}`, and the other three tools as plain
  JSON objects.
- Move your project into `work/devkit/` yourself; `pycourse start boss-devkit-final --scaffold`
  gives a scaffold with stubs only and does not touch your files. `start` adds only the new
  `pyproject.toml`, which for now has only the table `[project]`; your `devkit/server.py` and the
  other files stay as they are.
