import dataclasses
import http.client
import importlib
import json
import socket
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import ModuleType

import pytest
from pckit.testing import work_dir

SAMPLE_REPOS = Path(__file__).parent / "data" / "repos.json"
SLOW_SECONDS = 2.0
BAD_PORT_URL = "http://127.0.0.1:oops/repos"
TRUNCATED_BODY = b'{"repos": ['
# Only the name of this constant may appear in a traceback line of the test itself.
HIDDEN_QUERY_VALUE = "hush-hush"
# urllib follows a redirect only to http, https and ftp.
REFUSED_REDIRECTS = {
    "/redirect-gopher": (
        f"gopher://user:{HIDDEN_QUERY_VALUE}@127.0.0.1/x?token={HIDDEN_QUERY_VALUE}"
    ),
    "/redirect-file": f"file:///repos.json?token={HIDDEN_QUERY_VALUE}",
}


# A module counts as learner code when it is devkit or its file lies in the work folder
# (a top-level helper of the learner, for example), outside tests/.
def is_work_module(module: ModuleType | None, key: str, folder: Path) -> bool:
    if key.split(".")[0] == "devkit":
        return True
    file = getattr(module, "__file__", None)
    if not isinstance(file, str):
        return False
    path = Path(file).resolve()
    return path.is_relative_to(folder) and not path.is_relative_to(folder / "tests")


# The module is imported as devkit.NAME, the way the package runs, so relative imports
# such as "from .logs import ..." work. Every learner module is dropped first, so each
# call gets fresh work folder code and one Repo class, not a stale copy in a helper.
def load_devkit_module(name: str) -> ModuleType:
    folder = work_dir().resolve()
    if sys.path[:1] != [str(folder)]:
        sys.path.insert(0, str(folder))
    stale = [
        key
        for key, module in list(sys.modules.items())
        if is_work_module(module, key, folder)
    ]
    for key in stale:
        del sys.modules[key]
    importlib.invalidate_caches()
    module = importlib.import_module(f"devkit.{name}")
    expected = folder / "devkit" / f"{name}.py"
    assert Path(str(module.__file__)).resolve() == expected, module.__file__
    return module


class ApiServer(ThreadingHTTPServer):
    # Handler threads are daemons, so shutdown never waits for a sleeping /slow.
    daemon_threads = True
    accept_headers: list[str | None]
    requests: list[tuple[str, str]]


class ApiHandler(BaseHTTPRequestHandler):
    server: ApiServer

    def answer(self, status: int, content_type: str, body: bytes) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except BrokenPipeError, ConnectionResetError:
            # A client that gave up on /slow has closed its socket already.
            pass

    def do_GET(self) -> None:
        self.server.accept_headers.append(self.headers.get("Accept"))
        self.server.requests.append((self.command, self.path))
        # Through a proxy the request line holds the whole URL, not just the path.
        path = urllib.parse.urlsplit(self.path).path
        if path == "/repos":
            self.answer(200, "application/json", SAMPLE_REPOS.read_bytes())
        elif path == "/missing":
            self.answer(404, "application/json", b'{"error": "not found"}')
        elif path == "/broken":
            self.answer(200, "text/plain", b"not json")
        elif path == "/bad-bytes":
            self.answer(200, "application/json", b'{"note": "\xff"}')
        elif path == "/list":
            self.answer(200, "application/json", '[1, "два"]'.encode())
        elif path == "/utf-16":
            body = '{"язык": "Python"}'.encode("utf-16")
            self.answer(200, "application/json", body)
        elif path == "/null":
            self.answer(200, "application/json", b"null")
        elif path == "/truncated":
            self.truncated()
        elif path == "/redirect-bad":
            self.redirect_bad()
        elif path in REFUSED_REDIRECTS:
            self.redirect(REFUSED_REDIRECTS[path])
        elif path == "/slow":
            time.sleep(SLOW_SECONDS)
            self.answer(200, "application/json", b'{"ok": true}')
        else:
            self.answer(404, "text/plain", b"unknown path")

    # Announces a longer body than it sends; HTTP/1.0 then closes the connection.
    def truncated(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(TRUNCATED_BODY) + 20))
        self.end_headers()
        self.wfile.write(TRUNCATED_BODY)

    # urllib follows the redirect and fails to parse the target inside opener.open.
    def redirect_bad(self) -> None:
        self.redirect("http://[")

    def redirect(self, location: str) -> None:
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        pass


# A proxy from the environment of the learner must not take any request: "*" bypasses
# proxies for every host, the bad-port URL included.
@pytest.fixture(autouse=True)
def no_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.setenv(name, "*")
    reset_global_opener(monkeypatch)


# urlopen builds its global opener once and keeps it; the proxy settings of the
# environment are read only then, so every phase with another environment drops it.
def reset_global_opener(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(urllib.request, "_opener", None)


@pytest.fixture
def api_server() -> Iterator[ApiServer]:
    server = ApiServer(("127.0.0.1", 0), ApiHandler)
    server.accept_headers = []
    server.requests = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture
def base_url(api_server: ApiServer) -> str:
    return f"http://127.0.0.1:{api_server.server_address[1]}"


def load_api_module() -> ModuleType:
    return load_devkit_module("api")


# Every ApiError is raised from None: the original error stays in __context__ for code,
# while the formatted traceback does not print it, because urllib errors may quote the
# whole URL, query and user info too.
def hidden_original(error: BaseException) -> BaseException | None:
    assert error.__cause__ is None, error.__cause__
    assert error.__suppress_context__, (
        "raise ApiError(...) from None hides the original"
    )
    return error.__context__


# The errors traceback prints as chained, by the same rule it uses: __cause__ first,
# else a __context__ that from None does not hide; members of a group are walked too.
def shown_chained(error: BaseException) -> list[BaseException]:
    shown: list[BaseException] = []
    seen: set[int] = set()
    pending = [error]
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        linked = current.__cause__
        if linked is None and not current.__suppress_context__:
            linked = current.__context__
        if linked is not None:
            shown.append(linked)
            pending.append(linked)
        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)
    return shown


# A refusal shows no original error: there is none, or from None hides it.
def check_no_shown_original(error: BaseException) -> None:
    assert error.__cause__ is None, error.__cause__
    assert error.__suppress_context__ or error.__context__ is None, (
        "the ApiError shows no original error: raise it from None"
    )
    assert shown_chained(error) == [], (
        "the ApiError shows no original error: raise it from None"
    )


def test_fetch_json_returns_parsed_body(
    base_url: str, api_server: ApiServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = load_api_module()
    body = api.fetch_json(f"{base_url}/repos", 5.0)
    assert api_server.accept_headers == ["application/json"]
    assert type(body) is dict
    assert body == json.loads(SAMPLE_REPOS.read_text(encoding="utf-8"))
    # The body is UTF-8 JSON with a Cyrillic description.
    assert body["repos"][0]["description"] == "маршрутизатор алертов дежурной смены"
    assert api.fetch_json(f"{base_url}/slow", 5.0) == {"ok": True}
    # Any JSON value can be the top level, null included.
    assert api.fetch_json(f"{base_url}/list", 5.0) == [1, "два"]
    assert api.fetch_json(f"{base_url}/null", 5.0) is None
    # json.loads detects UTF-16 by its byte order mark.
    assert api.fetch_json(f"{base_url}/utf-16", 5.0) == {"язык": "Python"}
    assert issubclass(api.ApiError, Exception)
    # Only http and https: urllib would also read a local file: URL.
    with pytest.raises(api.ApiError) as local_file:
        api.fetch_json(SAMPLE_REPOS.resolve().as_uri(), 5.0)
    check_no_shown_original(local_file.value)
    # The scheme is refused before the path is looked at, so there is no cause.
    with pytest.raises(api.ApiError) as bad_scheme:
        api.fetch_json("file:///путь", 1.0)
    check_no_shown_original(bad_scheme.value)
    # urlsplit itself raises ValueError for an unclosed IPv6 bracket. Its text is not
    # chained: for some hosts it quotes the whole netloc, see the test below.
    with pytest.raises(api.ApiError) as bad_url:
        api.fetch_json("file://[", 1.0)
    check_no_shown_original(bad_url.value)
    with pytest.raises(api.ApiError) as bad_port:
        api.fetch_json(BAD_PORT_URL, 1.0)
    check_no_shown_original(bad_port.value)
    # A redirect to an unparsable URL raises ValueError inside the request itself.
    with pytest.raises(api.ApiError) as bad_redirect:
        api.fetch_json(f"{base_url}/redirect-bad", 5.0)
    assert isinstance(hidden_original(bad_redirect.value), ValueError), (
        bad_redirect.value.__context__
    )
    # http.client writes the request line in ASCII: a raw Cyrillic path cannot go out.
    with pytest.raises(api.ApiError) as not_ascii:
        api.fetch_json(f"{base_url}/путь", 1.0)
    assert isinstance(hidden_original(not_ascii.value), UnicodeEncodeError), (
        not_ascii.value.__context__
    )
    # urllib strips a trailing U+00A0 and would send GET /repos: such a URL is refused
    # before any request.
    api_server.requests.clear()
    for tail in ("/repos\u00a0", "/repos?q=1\u00a0"):
        with pytest.raises(api.ApiError) as trailing_space:
            api.fetch_json(base_url + tail, 1.0)
        assert isinstance(hidden_original(trailing_space.value), UnicodeEncodeError), (
            trailing_space.value.__context__
        )
    assert api_server.requests == []
    # The fragment is not sent: neither directly nor through a proxy, which gets the
    # whole URL in its request line. The test server plays the proxy here.
    reset_global_opener(monkeypatch)
    api_server.requests.clear()
    assert api.fetch_json(f"{base_url}/list?page=2#путь", 5.0) == [1, "два"]
    assert api_server.requests == [("GET", "/list?page=2")]
    # Environment keys are case-insensitive on Windows: one delenv may remove both.
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("http_proxy", base_url)
    # Loaded after the environment change, so an opener built at import sees the proxy.
    reset_global_opener(monkeypatch)
    proxied = load_api_module()
    api_server.requests.clear()
    assert proxied.fetch_json(f"{base_url}/list?page=2#путь", 5.0) == [1, "два"]
    assert api_server.requests == [("GET", f"{base_url}/list?page=2")]
    # The port is checked before the request, so a proxy never gets a bad-port URL.
    api_server.requests.clear()
    with pytest.raises(proxied.ApiError) as proxied_bad_port:
        proxied.fetch_json(BAD_PORT_URL, 1.0)
    check_no_shown_original(proxied_bad_port.value)
    # A raw Cyrillic path is refused before the proxy too.
    with pytest.raises(proxied.ApiError) as proxied_not_ascii:
        proxied.fetch_json(f"{base_url}/путь", 1.0)
    assert isinstance(hidden_original(proxied_not_ascii.value), UnicodeEncodeError), (
        proxied_not_ascii.value.__context__
    )
    assert api_server.requests == []


def test_invalid_url_hides_the_query_in_the_whole_traceback(
    base_url: str, api_server: ApiServer
) -> None:
    api = load_api_module()
    api_server.requests.clear()
    for path in ("/a b", "/re\x01pos"):
        with pytest.raises(api.ApiError) as invalid:
            api.fetch_json(f"{base_url}{path}?token={HIDDEN_QUERY_VALUE}", 1.0)
        assert invalid.value.__cause__ is None, invalid.value.__cause__
        # The context would print the original InvalidURL text, the whole URL with it.
        shown = "".join(traceback.format_exception(invalid.value))
        assert HIDDEN_QUERY_VALUE not in shown, shown
    assert api_server.requests == []


def test_tab_or_line_break_in_the_path_is_refused_with_a_fragment_too(
    base_url: str, api_server: ApiServer
) -> None:
    api = load_api_module()
    api_server.requests.clear()
    # urldefrag drops tabs and line breaks, so "/re\tpos#f" must not go out as /repos.
    for char in ("\t", "\n", "\r"):
        for tail in ("", "#f"):
            with pytest.raises(api.ApiError) as invalid:
                api.fetch_json(f"{base_url}/re{char}pos{tail}", 1.0)
            assert invalid.value.__cause__ is None, invalid.value.__cause__
    assert api_server.requests == []


def test_unparsable_url_hides_the_netloc_in_the_whole_traceback(
    api_server: ApiServer,
) -> None:
    api = load_api_module()
    api_server.requests.clear()
    # U+2100 turns into "a/c" under NFKC, so urlsplit refuses the host with a text that
    # quotes the whole netloc, the password with it.
    for url in (
        f"http://user:{HIDDEN_QUERY_VALUE}@ex\u2100ample.com/repos",
        f"http://user:{HIDDEN_QUERY_VALUE}@[::1/repos",
    ):
        with pytest.raises(api.ApiError) as invalid:
            api.fetch_json(url, 1.0)
        assert invalid.value.__cause__ is None, invalid.value.__cause__
        shown = "".join(traceback.format_exception(invalid.value))
        assert HIDDEN_QUERY_VALUE not in shown, shown
        assert "user:" not in shown, shown
    assert api_server.requests == []


def test_refused_redirect_hides_the_location_in_the_whole_traceback(
    base_url: str,
) -> None:
    api = load_api_module()
    # For a scheme urllib does not follow it raises HTTPError 302 whose text quotes the
    # whole Location, query and user info too.
    for path in REFUSED_REDIRECTS:
        with pytest.raises(api.ApiError, match=r"\b302\b") as refused:
            api.fetch_json(f"{base_url}{path}", 5.0)
        original = hidden_original(refused.value)
        assert isinstance(original, urllib.error.HTTPError), original
        assert HIDDEN_QUERY_VALUE in str(original), "the test server sent no secret"
        shown = "".join(traceback.format_exception(refused.value))
        assert HIDDEN_QUERY_VALUE not in shown, shown


def test_http_error_raises_api_error(base_url: str) -> None:
    api = load_api_module()
    with pytest.raises(api.ApiError, match=r"\b404\b") as info:
        api.fetch_json(f"{base_url}/missing", 5.0)
    cause = hidden_original(info.value)
    assert isinstance(cause, urllib.error.HTTPError), cause
    assert cause.code == 404


def too_deep(decoder: json.JSONDecoder, text: str) -> object:
    raise RecursionError("maximum recursion depth exceeded while decoding a JSON array")


def plain_value_error(decoder: json.JSONDecoder, text: str) -> object:
    raise ValueError("Exceeds the limit (4300 digits) for integer string conversion")


def test_non_json_body_raises_api_error(
    base_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = load_api_module()
    with pytest.raises(api.ApiError) as info:
        api.fetch_json(f"{base_url}/broken", 5.0)
    assert isinstance(hidden_original(info.value), json.JSONDecodeError), (
        info.value.__context__
    )
    # Byte 0xFF inside the JSON string cannot be decoded: json.loads raises
    # UnicodeDecodeError, a ValueError.
    with pytest.raises(api.ApiError) as undecodable:
        api.fetch_json(f"{base_url}/bad-bytes", 5.0)
    assert isinstance(hidden_original(undecodable.value), UnicodeDecodeError), (
        undecodable.value.__context__
    )
    # The headers arrive, then the connection ends before Content-Length bytes.
    with pytest.raises(api.ApiError) as cut:
        api.fetch_json(f"{base_url}/truncated", 5.0)
    assert isinstance(hidden_original(cut.value), http.client.IncompleteRead), (
        cut.value.__context__
    )
    # json.loads(b"[" * 200000) raises RecursionError, which is not a ValueError. The
    # depth that triggers it depends on the platform, so the decoder raises it here.
    # json.loads, "from json import loads" and json.load all reach JSONDecoder.decode.
    monkeypatch.setattr(json.JSONDecoder, "decode", too_deep)
    with pytest.raises(api.ApiError) as deep:
        api.fetch_json(f"{base_url}/list", 5.0)
    assert isinstance(hidden_original(deep.value), RecursionError), (
        deep.value.__context__
    )
    # A number longer than 4300 digits gives a plain ValueError, not JSONDecodeError.
    monkeypatch.setattr(json.JSONDecoder, "decode", plain_value_error)
    with pytest.raises(api.ApiError) as plain:
        api.fetch_json(f"{base_url}/list", 5.0)
    assert type(hidden_original(plain.value)) is ValueError, plain.value.__context__


# A bound socket without listen() refuses connections, and while it stays bound no other
# program can take its port.
@contextmanager
def closed_port() -> Iterator[int]:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        yield port


# Walks __cause__, __context__ and URLError.reason, where urllib may keep the timeout.
def has_timeout(error: BaseException | None) -> bool:
    seen: set[int] = set()
    pending: list[BaseException | None] = [error]
    while pending:
        current = pending.pop()
        if current is None or id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, TimeoutError):
            return True
        pending.extend([current.__cause__, current.__context__])
        if isinstance(current, urllib.error.URLError) and isinstance(
            current.reason, BaseException
        ):
            pending.append(current.reason)
    return False


def test_timeout_raises_api_error(
    base_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = load_api_module()
    timeouts: list[float | None] = []
    create_connection = socket.create_connection

    def recording_connection(
        address: tuple[str, int],
        timeout: float | None = None,
        source_address: tuple[str, int] | None = None,
    ) -> socket.socket:
        timeouts.append(timeout)
        return create_connection(address, timeout, source_address)

    # http.client opens its sockets through socket.create_connection.
    monkeypatch.setattr(socket, "create_connection", recording_connection)
    with pytest.raises(api.ApiError) as info:
        api.fetch_json(f"{base_url}/slow", 0.5)
    assert timeouts == [0.5]
    assert isinstance(hidden_original(info.value), OSError), info.value.__context__
    assert has_timeout(info.value), info.value.__context__
    # Nobody listens on a closed port: a connection error is an ApiError too.
    with closed_port() as port, pytest.raises(api.ApiError) as refused:
        api.fetch_json(f"http://127.0.0.1:{port}/repos", 5.0)
    assert isinstance(hidden_original(refused.value), OSError), (
        refused.value.__context__
    )


def test_fetch_repos_builds_models(
    base_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = load_api_module()
    repos = api.fetch_repos(base_url)
    assert type(repos) is list
    # api.py imports the package module devkit.repos of the work folder, whatever the
    # import form; a copy of Repo inside api.py would be another class.
    repos_module = importlib.import_module("devkit.repos")
    assert (
        Path(str(repos_module.__file__)).resolve()
        == (work_dir() / "devkit" / "repos.py").resolve()
    )
    assert [type(repo) for repo in repos] == [repos_module.Repo] * 6
    # The API answer is the step 6 file, so both ways give equal models in one order.
    assert repos == repos_module.load_repos(SAMPLE_REPOS)
    assert dataclasses.astuple(repos[3]) == (
        "metrics-agent",
        "Python",
        15,
        False,
        ("metrics", "агент"),
    )
    assert [repo.name for repo in repos] == [
        "alert-router",
        "log-shipper",
        "old-poller",
        "metrics-agent",
        "legacy-cron",
        "status-board",
    ]
    assert api.fetch_repos(base_url + "/", 2.0) == repos
    # An error of Repo.from_dict passes through as is: the very same instance.
    record_error = ValueError("key 'stars' must be an int >= 0")

    def failing_from_dict(cls: type, data: object) -> object:
        raise record_error

    with monkeypatch.context() as patched:
        patched.setattr(repos_module.Repo, "from_dict", classmethod(failing_from_dict))
        with pytest.raises(ValueError) as passed:
            api.fetch_repos(base_url, 2.0)
    assert passed.value is record_error, passed.value
    calls: list[tuple[str, float]] = []
    answer: dict[str, object] = {}

    # fetch_repos goes through fetch_json, so a fake one gives it other bodies.
    def fake_fetch_json(url: str, timeout: float) -> object:
        calls.append((url, timeout))
        return answer["body"]

    monkeypatch.setattr(api, "fetch_json", fake_fetch_json)
    # A non-object anywhere in the list is a shape error, before or after a bad object.
    shapes: list[object] = [
        {"items": []},
        [],
        {"repos": {"name": "x"}},
        {"repos": [1]},
        {"repos": [{}, 1]},
        {"repos": [1, {}]},
    ]
    for body in shapes:
        answer["body"] = body
        with pytest.raises(api.ApiError):
            api.fetch_repos("http://127.0.0.1:9")
    assert calls[0] == ("http://127.0.0.1:9/repos", 5.0)
    answer["body"] = {"repos": []}
    assert api.fetch_repos("http://127.0.0.1:9") == []
    assert api.fetch_repos("http://127.0.0.1:9///", 2.0) == []
    assert calls[-1] == ("http://127.0.0.1:9/repos", 2.0)
    # A bad entry keeps the ValueError of Repo.from_dict: only "archived" is missing.
    entry: dict[str, object] = {
        "name": "x",
        "language": "Go",
        "stars": 1,
        "archived": False,
        "topics": [],
    }
    answer["body"] = {"repos": [{k: v for k, v in entry.items() if k != "archived"}]}
    with pytest.raises(ValueError, match=r"\barchived\b"):
        api.fetch_repos("http://127.0.0.1:9")
    answer["body"] = {"repos": [entry]}
    assert len(api.fetch_repos("http://127.0.0.1:9")) == 1
    # Names stay unique, as in load_repos of step 6.
    answer["body"] = {"repos": [entry, {**entry, "stars": 2}]}
    with pytest.raises(ValueError, match=r"\bname\b"):
        api.fetch_repos("http://127.0.0.1:9")
