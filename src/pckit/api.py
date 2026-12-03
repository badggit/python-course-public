"""HTTP client of the course site's kit API (stdlib urllib only).

Redirects are never followed, so the device key cannot leave for another address.
No result, detail or exception text ever carries the key or the Authorization header.
"""

import http.client
import json
import tomllib
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from email.message import Message
from pathlib import Path
from typing import IO, cast, override
from urllib.parse import urlsplit

from pckit import __version__
from pckit.keyfile import KEY_PATTERN, KEY_SEARCH_PATTERN, REDACTED, redact
from pckit.wire import (
    JsonValue,
    KitEvent,
    Outcome,
    ProtocolError,
    classify_http_error,
    event_to_json,
    parse_events_response,
    parse_retry_after,
    parse_whoami_response,
)

API_ORIGIN_VARIABLE = "PYCOURSE_API_ORIGIN"
KIT_CONFIG_FILE = "kit.toml"
USER_AGENT = f"pycourse/{__version__}"
WHOAMI_PATH = "/api/kit/whoami"
EVENTS_PATH = "/api/kit/events"
DEFAULT_TIMEOUT_S = 15.0
_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1"})
# The server's answers are small; anything bigger is not the contract.
_MAX_RESPONSE_BYTES = 1 << 20


class ConfigError(Exception):
    """The configured server address is not allowed (CLI exit code 4)."""


@dataclass(frozen=True)
class WhoamiOk:
    login: str
    github_id: str


@dataclass(frozen=True)
class InvalidKey:
    pass


@dataclass(frozen=True)
class Unavailable:
    detail: str


@dataclass(frozen=True)
class ProtocolFailure:
    status: int


@dataclass(frozen=True)
class Accepted:
    outcomes: list[Outcome | None]
    kit_update_required: bool


@dataclass(frozen=True)
class RateLimited:
    retry_after_s: int | None


@dataclass(frozen=True)
class TooLarge:
    pass


type WhoamiResult = WhoamiOk | InvalidKey | Unavailable | ProtocolFailure
type PostResult = (
    Accepted | InvalidKey | RateLimited | TooLarge | Unavailable | ProtocolFailure
)


_HTTPS_DEFAULT_PORT = 443


# The scheme and host are lowercased and a default https port is dropped, so one
# site always gets one spelling. http keeps its port: a bare http origin is refused.
def _validate_origin(raw: str) -> str:
    try:
        parts = urlsplit(raw)
        port = parts.port
    except ValueError as error:
        raise ConfigError("the server address is not a valid URL") from error
    host = parts.hostname
    if (
        not host
        or parts.username is not None
        or parts.password is not None
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
    ):
        raise ConfigError("the server address must be a bare origin like https://host")
    scheme = parts.scheme.lower()
    shown_host = f"[{host}]" if ":" in host else host
    if scheme == "https":
        if port is None or port == _HTTPS_DEFAULT_PORT:
            return f"https://{shown_host}"
        return f"https://{shown_host}:{port}"
    if scheme == "http" and host in _LOCAL_HOSTS and port is not None:
        return f"http://{shown_host}:{port}"
    raise ConfigError(
        "the server address must use https, or http://localhost or "
        "http://127.0.0.1 with a port"
    )


# A rejected address may carry a password or a token: only the scheme, host, port
# and path are shown, with a mark where user info, a query or a fragment was.
def shown_origin(raw: str) -> str:
    try:
        parts = urlsplit(raw.strip())
    except ValueError:
        return API_ORIGIN_VARIABLE
    _, at, host = parts.netloc.rpartition("@")
    shown = f"{parts.scheme}://" if parts.scheme else ""
    shown += (REDACTED + "@" if at else "") + host + parts.path
    if parts.query:
        shown += "?" + REDACTED
    if parts.fragment:
        shown += "#" + REDACTED
    return redact(shown)


def _origin_from_file(kit_root: Path) -> str:
    path = kit_root / KIT_CONFIG_FILE
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return ""
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ConfigError(f"{KIT_CONFIG_FILE} could not be read") from error
    value = data.get("api_origin", "")
    if not isinstance(value, str):
        raise ConfigError(f"api_origin in {KIT_CONFIG_FILE} must be a string")
    return value


# A set variable, even an empty one, overrides kit.toml entirely; an empty value
# from the chosen source means no server, so events stay queued.
def resolve_api_origin(env: Mapping[str, str], kit_root: Path) -> str | None:
    if API_ORIGIN_VARIABLE in env:
        raw = env[API_ORIGIN_VARIABLE].strip()
    else:
        raw = _origin_from_file(kit_root).strip()
    if not raw:
        return None
    return _validate_origin(raw)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    @override
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: Message,
        newurl: str,
    ) -> urllib.request.Request | None:
        return None


@dataclass(frozen=True)
class _Response:
    status: int
    body: bytes
    retry_after: str | None


def _unavailable(error: BaseException) -> Unavailable:
    # Only exception class names: messages may quote request details.
    names = [type(error).__name__]
    if isinstance(error, urllib.error.URLError) and isinstance(
        error.reason, BaseException
    ):
        names.append(type(error.reason).__name__)
    return Unavailable(redact(": ".join(names)))


def _parse_json(body: bytes) -> JsonValue:
    try:
        return cast("JsonValue", json.loads(body))
    except (ValueError, RecursionError) as error:
        raise ProtocolError("response is not valid JSON") from error


class KitApi:
    def __init__(self, origin: str, timeout_s: float = DEFAULT_TIMEOUT_S) -> None:
        self.origin = _validate_origin(origin)
        self.timeout_s = timeout_s
        handlers: list[urllib.request.BaseHandler] = [_NoRedirect()]
        # A local test server is never reached through a proxy.
        if urlsplit(self.origin).hostname in _LOCAL_HOSTS:
            handlers.append(urllib.request.ProxyHandler({}))
        self._opener = urllib.request.build_opener(*handlers)

    @override
    def __repr__(self) -> str:
        return f"KitApi(origin={self.origin!r})"

    def _request(
        self, path: str, key: str, body: bytes | None
    ) -> _Response | Unavailable | ProtocolFailure:
        if KEY_PATTERN.fullmatch(key) is None:
            raise ValueError("device key has an invalid format")
        headers = {"Authorization": f"Bearer {key}", "User-Agent": USER_AGENT}
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            self.origin + path,
            data=body,
            headers=headers,
            method="GET" if body is None else "POST",
        )
        try:
            with self._opener.open(request, timeout=self.timeout_s) as response:
                payload = response.read(_MAX_RESPONSE_BYTES + 1)
                if len(payload) > _MAX_RESPONSE_BYTES:
                    return ProtocolFailure(response.status)
                return _Response(response.status, payload, None)
        except urllib.error.HTTPError as error:
            with error:
                return _Response(error.code, b"", error.headers.get("Retry-After"))
        except (OSError, http.client.HTTPException) as error:
            return _unavailable(error)

    def whoami(self, key: str) -> WhoamiResult:
        response = self._request(WHOAMI_PATH, key, None)
        if isinstance(response, Unavailable | ProtocolFailure):
            return response
        status = response.status
        if status == 200:
            try:
                body = _parse_json(response.body)
                # A server echoing a key must not hand it to repr, state or output.
                if KEY_SEARCH_PATTERN.search(json.dumps(body, ensure_ascii=False)):
                    raise ProtocolError("whoami response carries a device key")
                info = parse_whoami_response(body)
            except ProtocolError:
                return ProtocolFailure(status)
            return WhoamiOk(info.login, info.github_id)
        if status < 400:
            return ProtocolFailure(status)
        action = classify_http_error(status)
        if action == "relink":
            return InvalidKey()
        if action == "retry-later":
            return Unavailable(f"HTTP {status}")
        return ProtocolFailure(status)

    def post_events(self, key: str, events: Sequence[KitEvent]) -> PostResult:
        envelope: dict[str, JsonValue] = {
            "events": [event_to_json(event) for event in events]
        }
        body = encode_body(envelope)
        response = self._request(EVENTS_PATH, key, body)
        if isinstance(response, Unavailable | ProtocolFailure):
            return response
        status = response.status
        if status == 200:
            sent_ids = [event["eventId"] for event in events]
            try:
                outcomes, update = parse_events_response(
                    _parse_json(response.body), sent_ids
                )
            except ProtocolError:
                return ProtocolFailure(status)
            return Accepted(outcomes, update)
        if status < 400:
            return ProtocolFailure(status)
        match classify_http_error(status):
            case "relink":
                return InvalidKey()
            case "split":
                return TooLarge()
            case "retry-later" if status == 429:
                return RateLimited(parse_retry_after(response.retry_after))
            case "retry-later":
                return Unavailable(f"HTTP {status}")
            case "protocol-error":
                return ProtocolFailure(status)


# A link without a recorded origin, or with one that is no longer a valid address,
# never matches: its real site is unknown, and only a new link may send the key.
def link_origin_matches(stored: str | None, effective: str) -> bool:
    if stored is None:
        return False
    try:
        return _validate_origin(stored) == _validate_origin(effective)
    except ConfigError:
        return False


def encode_body(envelope: dict[str, JsonValue]) -> bytes:
    return json.dumps(envelope, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )
