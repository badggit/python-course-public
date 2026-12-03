"""Kit side of the pinned wire contract of POST /api/kit/events and GET /api/kit/whoami.

The server's schemas are the source of truth; the validators here mirror them so the
kit never queues an event the server would reject as invalid.
"""

import hashlib
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, TypedDict

type JsonValue = (
    bool | int | float | str | list[JsonValue] | dict[str, JsonValue] | None
)

# Every pattern is applied with fullmatch, so "$" cannot accept a trailing newline.
EVENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
KIT_EVENT_ID_PATTERN = re.compile(r"^kx-[0-9a-f]{32}$")
EXERCISE_ID_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
POSITIONAL_ID_PATTERN = re.compile(r"^[a-z][0-9]+$")
KIT_VERSION_PATTERN = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
GITHUB_ID_PATTERN = re.compile(r"^[1-9][0-9]{0,19}$")
LOCAL_DATE_PATTERN = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")
# Zod's z.iso.datetime({ offset: true }): seconds required, any fraction, Z or +-hh:mm.
TIMESTAMP_PATTERN = re.compile(
    r"^([0-9]{4})-([0-9]{2})-([0-9]{2})T([01][0-9]|2[0-3]):([0-5][0-9]):([0-5][0-9])(\.[0-9]+)?"
    r"(Z|([+-])([01][0-9]|2[0-3]):([0-5][0-9]))$"
)

MAX_EXERCISE_ID_LENGTH = 64
# Mirrors of MAX_TIMESTAMP_LENGTH and MAX_KIT_VERSION_LENGTH in wire.ts; eventId is
# bounded to 128 by its pattern, like the server's MAX_ITEM_ID_LENGTH.
MAX_TIMESTAMP_LENGTH = 64
MAX_KIT_VERSION_LENGTH = 32
MAX_EVENTS_PER_REQUEST = 100
CHUNK_BODY_BYTES = 60 * 1024
# PostgreSQL has no year 0000, so the server rejects dates outside 0001-9999.
MIN_YEAR = 1
MAX_YEAR = 9999
EVENT_TYPE = "exercise-passed"

Status = Literal["stored", "duplicate", "unknown-exercise", "rejected"]
Reason = Literal[
    "invalid",
    "future",
    "local-date",
    "quota",
    "unknown-quiz",
    "mismatch",
    "review-not-open",
]
HttpAction = Literal["retry-later", "split", "relink", "protocol-error"]

_STATUSES: dict[str, Status] = {
    "stored": "stored",
    "duplicate": "duplicate",
    "unknown-exercise": "unknown-exercise",
    "rejected": "rejected",
}
_REASONS: dict[str, Reason] = {
    "invalid": "invalid",
    "future": "future",
    "local-date": "local-date",
    "quota": "quota",
    "unknown-quiz": "unknown-quiz",
    "mismatch": "mismatch",
    "review-not-open": "review-not-open",
}
_RESULT_KEYS = frozenset({"index", "eventId", "status", "reason"})
_RESPONSE_KEYS = frozenset({"results", "kitUpdateRequired"})
_MAX_SAFE_INTEGER = 2**53 - 1


class ProtocolError(Exception):
    """The server answered in a shape the contract does not allow."""


class KitEvent(TypedDict):
    eventId: str
    type: Literal["exercise-passed"]
    exerciseId: str
    occurredAt: str
    localDate: str
    kitVersion: str
    usedHint: bool


@dataclass(frozen=True)
class Outcome:
    event_id: str
    status: Status
    reason: Reason | None
    final: bool


@dataclass(frozen=True)
class WhoamiInfo:
    login: str
    github_id: str


def format_occurred_at(moment: datetime) -> str:
    offset = moment.utcoffset()
    if offset is None:
        raise ValueError("occurredAt needs a timezone-aware datetime")
    if offset % timedelta(minutes=1):
        # isoformat would print +hh:mm:ss, which the server's timestamp format rejects.
        raise ValueError("occurredAt offset must be a whole number of minutes")
    return moment.isoformat(timespec="milliseconds")


def local_date_of(occurred_at: str) -> str:
    return occurred_at[:10]


def derive_event_id(
    install_id: str, run_seq: int, exercise_id: str, occurred_at: str
) -> str:
    material = f"{install_id}\n{run_seq}\n{exercise_id}\n{occurred_at}".encode()
    return "kx-" + hashlib.sha256(material).hexdigest()[:32]


def build_event(
    *,
    install_id: str,
    run_seq: int,
    exercise_id: str,
    started_at: datetime,
    kit_version: str,
    used_hint: bool,
) -> KitEvent:
    occurred_at = format_occurred_at(started_at)
    event: KitEvent = {
        "eventId": derive_event_id(install_id, run_seq, exercise_id, occurred_at),
        "type": EVENT_TYPE,
        "exerciseId": exercise_id,
        "occurredAt": occurred_at,
        "localDate": local_date_of(occurred_at),
        "kitVersion": kit_version,
        "usedHint": used_hint,
    }
    violations = validate_event(event_to_json(event))
    if violations:
        raise ValueError("; ".join(violations))
    return event


def event_to_json(event: KitEvent) -> dict[str, JsonValue]:
    return {
        "eventId": event["eventId"],
        "type": event["type"],
        "exerciseId": event["exerciseId"],
        "occurredAt": event["occurredAt"],
        "localDate": event["localDate"],
        "kitVersion": event["kitVersion"],
        "usedHint": event["usedHint"],
    }


def _days_from_civil(year: int, month: int, day: int) -> int:
    # Proleptic Gregorian day number; unlike datetime it covers year 0000 like JS Date.
    shifted = year - 1 if month <= 2 else year
    era = shifted // 400
    year_of_era = shifted - era * 400
    day_of_year = (153 * (month + (-3 if month > 2 else 9)) + 2) // 5 + day - 1
    day_of_era = year_of_era * 365 + year_of_era // 4 - year_of_era // 100 + day_of_year
    return era * 146097 + day_of_era


def _year_of_day_number(days: int) -> int:
    era = days // 146097
    day_of_era = days - era * 146097
    year_of_era = (
        day_of_era - day_of_era // 1460 + day_of_era // 36524 - day_of_era // 146096
    ) // 365
    day_of_year = day_of_era - (
        365 * year_of_era + year_of_era // 4 - year_of_era // 100
    )
    month_index = (5 * day_of_year + 2) // 153
    month = month_index + 3 if month_index < 10 else month_index - 9
    year = year_of_era + era * 400
    return year + 1 if month <= 2 else year


def _is_calendar_date(year: int, month: int, day: int) -> bool:
    if not 1 <= month <= 12 or day < 1:
        return False
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    days_in_month = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    return day <= days_in_month[month - 1]


def _is_valid_local_date(value: str) -> bool:
    match = LOCAL_DATE_PATTERN.fullmatch(value)
    if match is None:
        return False
    year, month, day = (int(part) for part in match.groups())
    return year >= MIN_YEAR and _is_calendar_date(year, month, day)


def _is_valid_timestamp(value: str) -> bool:
    if len(value) > MAX_TIMESTAMP_LENGTH:
        return False
    match = TIMESTAMP_PATTERN.fullmatch(value)
    if match is None:
        return False
    year, month, day, hour, minute = (int(match.group(i)) for i in range(1, 6))
    if not _is_calendar_date(year, month, day):
        return False
    offset_minutes = 0
    if match.group(8) != "Z":
        sign = -1 if match.group(9) == "-" else 1
        offset_minutes = sign * (int(match.group(10)) * 60 + int(match.group(11)))
    utc_minutes = (
        _days_from_civil(year, month, day) * 1440 + hour * 60 + minute - offset_minutes
    )
    utc_year = _year_of_day_number(utc_minutes // 1440)
    return MIN_YEAR <= utc_year <= MAX_YEAR


def _is_exercise_id(value: str) -> bool:
    return (
        len(value) <= MAX_EXERCISE_ID_LENGTH
        and EXERCISE_ID_PATTERN.fullmatch(value) is not None
        and POSITIONAL_ID_PATTERN.fullmatch(value) is None
    )


def is_valid_kit_version(value: str) -> bool:
    return (
        len(value) <= MAX_KIT_VERSION_LENGTH
        and KIT_VERSION_PATTERN.fullmatch(value) is not None
    )


def _matches(pattern: re.Pattern[str]) -> Callable[[str], bool]:
    return lambda raw: pattern.fullmatch(raw) is not None


_STRING_FIELDS: tuple[tuple[str, Callable[[str], bool]], ...] = (
    ("eventId", _matches(EVENT_ID_PATTERN)),
    ("exerciseId", _is_exercise_id),
    ("occurredAt", _is_valid_timestamp),
    ("localDate", _is_valid_local_date),
    ("kitVersion", is_valid_kit_version),
)


def validate_event(value: JsonValue) -> list[str]:
    """Return the violations of KitEventSchema; unknown extra fields are ignored."""
    if not isinstance(value, dict):
        return ["event must be an object"]
    violations: list[str] = []
    if value.get("type") != EVENT_TYPE:
        violations.append(f'type must be "{EVENT_TYPE}"')
    for field, is_valid in _STRING_FIELDS:
        raw = value.get(field)
        if not isinstance(raw, str):
            violations.append(f"{field} must be a string")
        elif not is_valid(raw):
            violations.append(f"{field} has an invalid value")
    # Like Zod's .default(false): only an absent usedHint is allowed, null is not.
    if "usedHint" in value and not isinstance(value["usedHint"], bool):
        violations.append("usedHint must be a boolean")
    return violations


def normalize_event(value: JsonValue) -> KitEvent:
    """Return what the server's Zod parse would: known fields only, usedHint set."""
    violations = validate_event(value)
    if violations or not isinstance(value, dict):
        raise ValueError("; ".join(violations))
    return {
        "eventId": _require_string(value, "eventId"),
        "type": EVENT_TYPE,
        "exerciseId": _require_string(value, "exerciseId"),
        "occurredAt": _require_string(value, "occurredAt"),
        "localDate": _require_string(value, "localDate"),
        "kitVersion": _require_string(value, "kitVersion"),
        "usedHint": value.get("usedHint", False) is True,
    }


def _require_string(event: dict[str, JsonValue], field: str) -> str:
    raw = event.get(field)
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a string")
    return raw


def is_final(status: Status, reason: Reason | None) -> bool:
    """Mirror of isRetryable in wire.ts: only rejected/future may succeed later."""
    return not (status == "rejected" and reason == "future")


def _as_index(value: JsonValue) -> int | None:
    # JSON has one number type, so 1.0 is the same index as 1 for z.int().
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    # Range first: float() of a huge int would raise OverflowError.
    if not 0 <= value <= _MAX_SAFE_INTEGER or not float(value).is_integer():
        return None
    return int(value)


def _parse_result(value: JsonValue) -> tuple[int, str | None, Status, Reason | None]:
    if not isinstance(value, dict) or not value.keys() <= _RESULT_KEYS:
        raise ProtocolError("result must be an object with known fields only")
    index = _as_index(value.get("index"))
    event_id = value.get("eventId")
    status = value.get("status")
    if index is None:
        raise ProtocolError("result index must be a non-negative integer")
    if "eventId" not in value or (
        event_id is not None and not isinstance(event_id, str)
    ):
        raise ProtocolError("result eventId must be a string or null")
    if not isinstance(status, str) or status not in _STATUSES:
        raise ProtocolError("result status is unknown")
    reason: Reason | None = None
    if "reason" in value:
        raw_reason = value["reason"]
        if not isinstance(raw_reason, str) or raw_reason not in _REASONS:
            raise ProtocolError("result reason is unknown")
        reason = _REASONS[raw_reason]
    return index, event_id, _STATUSES[status], reason


def parse_events_response(
    body: JsonValue, sent_ids: Sequence[str]
) -> tuple[list[Outcome | None], bool]:
    """Map the results to the sent events by index.

    Any shape error raises ProtocolError so the caller leaves the queue untouched.
    A result whose eventId differs from the id sent at its index becomes None
    and stays pending.
    """
    if not isinstance(body, dict) or body.keys() != _RESPONSE_KEYS:
        raise ProtocolError("response must have exactly results and kitUpdateRequired")
    results = body["results"]
    kit_update_required = body["kitUpdateRequired"]
    if not isinstance(results, list) or not isinstance(kit_update_required, bool):
        raise ProtocolError("response fields have the wrong types")
    by_index: dict[int, Outcome | None] = {}
    for raw in results:
        index, event_id, status, reason = _parse_result(raw)
        if index >= len(sent_ids):
            raise ProtocolError(f"result index {index} is outside the sent batch")
        if index in by_index:
            raise ProtocolError(f"result index {index} is repeated")
        sent_id = sent_ids[index]
        by_index[index] = (
            Outcome(sent_id, status, reason, final=is_final(status, reason))
            if event_id == sent_id
            else None
        )
    if len(by_index) != len(sent_ids):
        raise ProtocolError("response misses results for some sent events")
    return [by_index[index] for index in range(len(sent_ids))], kit_update_required


def classify_http_error(status: int) -> HttpAction:
    if status == 429 or 500 <= status <= 599:
        return "retry-later"
    if status == 413:
        return "split"
    if status == 401:
        return "relink"
    return "protocol-error"


_RETRY_AFTER_MAX_DIGITS = 6


def parse_retry_after(value: str | None) -> int | None:
    """Seconds from a Retry-After header; the server never sends the HTTP-date form."""
    if value is None:
        return None
    stripped = value.strip()
    # A longer value is no real wait time, and int() refuses over 4300 digits anyway.
    if re.fullmatch(rf"[0-9]{{1,{_RETRY_AFTER_MAX_DIGITS}}}", stripped) is None:
        return None
    return int(stripped)


def parse_whoami_response(body: JsonValue) -> WhoamiInfo:
    if not isinstance(body, dict):
        raise ProtocolError("whoami response must be an object")
    login = body.get("login")
    github_id = body.get("githubId")
    if not isinstance(login, str) or not login:
        raise ProtocolError("whoami login must be a non-empty string")
    if not isinstance(github_id, str) or GITHUB_ID_PATTERN.fullmatch(github_id) is None:
        raise ProtocolError("whoami githubId must be a decimal GitHub id string")
    return WhoamiInfo(login, github_id)
