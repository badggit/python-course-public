# Boss: API client

The list of repositories now comes from an internal API, not from a file, and a 404 response must
not pass for success.

This is the eighth step of the project `devkit`: the module `devkit/api.py` goes to the API through
`urllib.request` and turns any failure of a request into one clear error `ApiError`.

## Task

The structure of `work/devkit/` after this step:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    api.py
    cli.py
    logs.py
    report.py
    repos.py
```

The files of steps 1-7 stay as they were. The new file `devkit/api.py` contains:

- `class ApiError(Exception)` - the request did not give a usable JSON response;
- `fetch_json(url: str, timeout: float) -> object` - sends a `GET` request through `urllib.request`
  with the header `Accept: application/json` and returns the parsed JSON body (`dict`, `list` or
  another JSON value). The body is parsed with `json.loads` as it is: it detects UTF-8, UTF-16 and
  UTF-32 itself. The tests send JSON in UTF-8, except `/utf-16` (UTF-16 with a BOM), so a solution
  with `body.decode("utf-8")` before `json.loads` breaks on this response: give `json.loads` the
  bytes themselves. Values like `NaN` are not checked separately. `timeout` is not a deadline for
  the whole request: `urllib` uses it to limit each blocking socket action (the connection, each
  read), so a server that sends the body in parts with pauses shorter than `timeout` can stretch
  the request beyond `timeout`. `ApiError` is always raised with `raise ... from None`: the original
  error stays in `__context__`, so code can still read it, but the traceback does not print
  it, because the text of a `urllib` error can repeat the whole address. For example, a
  redirect to a scheme that `urllib` does not follow (`Location: gopher://...?token=...`) gives
  `HTTPError` 302 with the whole `Location` in its text, query string too. The tests expect
  `__cause__` to be `None` and check the type in `__context__`:

  | When | What is in `__context__` |
  |-------|-------------------------|
  | the response status is 400 or more, or a redirect to a scheme other than `http`, `https` and `ftp` (`/redirect-gopher`, `/redirect-file`: `urllib` refuses to follow it with code 302); the message has the status code as a separate word, for example `GET http://127.0.0.1:8000/missing failed with HTTP 404`, and no text of the `HTTPError` | `urllib.error.HTTPError` |
  | the body is not JSON | `json.JSONDecodeError` (it is a `ValueError`) |
  | an integer in the body is longer than 4300 digits: `json.loads` converts such a number with `int`, and `json.loads(b"1" * 4301)` raises a plain `ValueError` by default, not `json.JSONDecodeError`, so parsing catches all of `ValueError`. A fractional number does not hit this limit: `json.loads("1." + "2" * 4301)` is parsed into a `float` without an error | `ValueError` |
  | the body cannot be decoded, for example the byte `0xFF` inside a string of the `/bad-bytes` response | `UnicodeDecodeError` (it is a `ValueError`) |
  | the nesting is too deep, for example `b"[" * 200000` | `RecursionError`; it is not a `ValueError`, so parsing catches `(ValueError, RecursionError)` |
  | the connection broke before the whole body from `Content-Length` arrived | `http.client.IncompleteRead` (a subclass of `http.client.HTTPException`, but not of `OSError`) |
  | there is no connection (nobody listens on the port) or the server is silent longer than `timeout` | `OSError` (`URLError`, `TimeoutError`) |
  | the address cannot be parsed: `urllib.parse.urlsplit("file://[")`, or the host name has a character that NFKC normalization turns into `/`, `?`, `#`, `@` or `:`, for example U+2100 (it becomes `a/c`). The text of such a `ValueError` repeats the whole `netloc` together with `user:password@`, so the message of `ApiError` has no text of the original error: neither the message nor the traceback shows the password | the type is not checked (`ValueError` in the reference) |
  | a redirect to such an address (`Location: http://[`): the error comes already inside `opener.open`, so the `try` around the request catches `ValueError` too | `ValueError` |
  | a bad port (`http://127.0.0.1:oops/repos`): `urlsplit` does not check the port itself, while reading `urlsplit(url).port` raises an error before the request, so that such an address does not go to a proxy | the type is not checked (`ValueError` in the reference) |
  | a path or a query string after `?` with non-ASCII characters without percent-encoding, for example `/путь` or a non-breaking space U+00A0 at the end (urllib silently strips it and would send `GET /repos`): `fetch_json` encodes them with `.encode("ascii")` before the request | `UnicodeEncodeError` |
  | a space or a control character in the path, for example `http://127.0.0.1:8000/a b?token=x`: `http.client` raises `http.client.InvalidURL`, and its text repeats the whole address with the query string, so the message of `ApiError` has no text of the original error: neither the message nor the traceback shows the query string | the type is not checked (`http.client.InvalidURL` in the reference) |
  | a tab `\t` or a line break `\n`, `\r` in the address before `#`, also together with a fragment, for example `/re\tpos#f`: `urlsplit` and `urldefrag` silently remove these characters and would send `GET /repos`, so `fetch_json` looks for them in `url.partition("#")[0]` before any request | the type is not checked (`ValueError` in the reference) |
  | the address is neither `http` nor `https`, for example `file:` | no original error |

  The scheme check is needed because `urllib` can also read local files, and an API client does
  not need that. It applies to the given address: `urllib` handles redirects itself, and this
  check does not see their addresses. The scheme is checked right after `urlsplit`, before the
  port, the path and the query string, so `fetch_json("file:///путь", 1.0)` gives `ApiError`
  without an original error. The server does not need the fragment after `#`: `fetch_json` cuts it
  off with `urllib.parse.urldefrag(url).url` and opens the address without it, so
  `http://127.0.0.1:PORT/repos#путь` works as `/repos`, including through a proxy from
  `http_proxy` (the proxy gets the whole address in the request line);
- `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]` - calls
  `fetch_json(f"{base_url}/repos", timeout)` (trailing slashes of `base_url` are dropped) and
  builds a `Repo` from each entry with `Repo.from_dict` from `devkit/repos.py`, in the order of the
  response. If the response is not an object with the key `"repos"` whose value is a list of
  objects, `ApiError` is raised; the shape is checked for the whole list before the first entry,
  so `[{}, 1]` and `[1, {}]` both give `ApiError`. An entry with wrong fields gives `ValueError`
  from `Repo.from_dict` as it is. Repository names are unique by the same rule as in `load_repos`
  of step 6: a second repository with the same `name` gives `ValueError` with the word `name`.
  `fetch_repos` calls the function `fetch_json` of this module: a test replaces it to check
  responses without the list `repos`.

The `/repos` response is the same JSON as the repositories file of step 6:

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

## How to check

```sh
uv run pycourse start boss-api-client
uv run pycourse check boss-api-client
uv run pycourse hint boss-api-client
```

The tests start a local `http.server` server on `127.0.0.1` with a free port and pass its address
`http://127.0.0.1:PORT`. During the tests `no_proxy` and `NO_PROXY` are `*`, so the proxy from
your environment does not get a single request; one check removes them and makes the test server
itself a proxy for the address with a fragment and for the address with a bad port (it must not
reach the proxy). The server answers on these paths (through the proxy the path is taken from the
full address):

| Path | Status | Content-Type | Body |
|------|--------|--------------|------|
| `/repos` | 200 | `application/json` | the repositories JSON |
| `/missing` | 404 | `application/json` | `{"error": "not found"}` |
| `/broken` | 200 | `text/plain` | `not json` |
| `/bad-bytes` | 200 | `application/json` | `{"note": "` + the byte `0xFF` + `"}` |
| `/list` | 200 | `application/json` | `[1, "два"]` |
| `/null` | 200 | `application/json` | `null` |
| `/utf-16` | 200 | `application/json` | `{"язык": "Python"}` in UTF-16 with a BOM |
| `/truncated` | 200 | `application/json` | `{"repos": [` with `Content-Length` 20 bytes larger, then the connection is closed |
| `/redirect-bad` | 302 | - | empty, `Location: http://[` |
| `/redirect-gopher` | 302 | - | empty, `Location: gopher://user:...@127.0.0.1/x?token=...` |
| `/redirect-file` | 302 | - | empty, `Location: file:///repos.json?token=...` |
| `/slow` | 200 | `application/json` | `{"ok": true}` after 2 s |

The timeout test calls `/slow` with `timeout=0.5`, checks that the connection is opened with
exactly this timeout, and expects `ApiError` whose chain (`__context__` or
`URLError.reason`) has `TimeoutError`. The tests of these two redirects check that the password and the
`token` value are not in `traceback.format_exception` of the `ApiError`.
The data for `/repos` is in `tests/data/repos.json` of the exercise. The checks of the previous
steps `uv run pycourse check boss-log-levels`, `uv run pycourse check boss-log-summary`,
`uv run pycourse check boss-log-pipeline`, `uv run pycourse check boss-devkit-package`,
`uv run pycourse check boss-devkit-cli`, `uv run pycourse check boss-repo-models` and
`uv run pycourse check boss-typed-devkit` must pass too.

## Moving on from the previous step

- Stays: `logtools.py` with six lines of re-export from `devkit.logs`, `devkit/__init__.py`
  (a docstring), `devkit/logs.py`, `devkit/cli.py` and `devkit/__main__.py` with the subcommands
  `levels`, `services` and `top`; `devkit/repos.py` with `@dataclass(frozen=True) class Repo` and
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` and
  `summarize_repos`; `devkit/report.py` with the first line `# pyright: strict`.
- New: the file `devkit/api.py` with `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` and
  `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`.
- Move your project into `work/devkit/` yourself; `pycourse start boss-api-client --scaffold`
  gives a scaffold with stubs only and does not touch your files. `start` adds only the new
  `devkit/api.py` with stubs, the rest of your files stay as they are.
