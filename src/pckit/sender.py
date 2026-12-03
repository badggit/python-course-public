"""Idempotent sending of the local result queue.

The state lock is never held during a request: the queue is read under one lock,
sent without it, and each accepted batch is applied by eventId under a new lock,
so applying the same answer twice is harmless.
"""

from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal

from pckit.api import (
    Accepted,
    InvalidKey,
    KitApi,
    ProtocolFailure,
    RateLimited,
    TooLarge,
    Unavailable,
    encode_body,
    link_origin_matches,
)
from pckit.keyfile import key_fingerprint, read_key
from pckit.store import (
    Delivery,
    ResultRecord,
    SkipTarget,
    State,
    StateStore,
    apply_outcomes,
    foreign_pending_count,
    mark_refused_alone,
    send_snapshot,
    skip_marked,
    skip_target,
)
from pckit.wire import (
    CHUNK_BODY_BYTES,
    EVENT_TYPE,
    MAX_EVENTS_PER_REQUEST,
    KitEvent,
    event_to_json,
)

StopReason = Literal[
    "invalid-key",
    "rate-limited",
    "unavailable",
    "protocol-error",
    "not-configured",
    "not-linked",
    "key-mismatch",
    "origin-mismatch",
    "link-changed",
    "mark-moved",
]


TOO_LARGE_OUTCOME: tuple[Delivery, str | None] = ("rejected", "too-large")
# Local reason of the pending event that a 413 refused when it was sent alone, although
# it fits the server limit: the next send tries it after every other event, so one
# event a proxy always refuses no longer blocks the rest of the queue. At most one
# event carries it: the one refused alone in the latest send that hit such a 413.
REFUSED_SMALL_REASON = "refused-small-413"
REFUSED_SMALL_OUTCOME: tuple[Delivery, str | None] = ("pending", REFUSED_SMALL_REASON)
# `send --skip-refused` gives up on that event: it stays on this computer only. It is
# not "rejected": as far as this computer knows, the server never stored it.
SKIPPED_OUTCOME: tuple[Delivery, str | None] = ("skipped", REFUSED_SMALL_REASON)
# Mirrors the server's body limit for kit requests; CHUNK_BODY_BYTES stays
# below it so a whole batch never reaches the limit by packing alone.
SERVER_BODY_BYTES = 64 * 1024


@dataclass
class SendReport:
    # Distinct events that went out in at least one request.
    attempted: int = 0
    # Count per final delivery status written in this run.
    final: dict[str, int] = field(default_factory=dict[str, int])
    # Events of the current owner still pending after this run.
    kept: int = 0
    foreign: int = 0
    # Events of the linked owner queued for another site; they stay queued.
    other_origin: int = 0
    kit_update_required: bool = False
    # The event refused with 413 although it fits the server limit, plus every event
    # not sent after it; all of them stay queued.
    refused_small: int = 0
    # Events dropped by `send --skip-refused` before anything was sent.
    skipped: int = 0
    # Another command was sending, and this one waited for it to finish.
    waited: bool = False
    stop: StopReason | None = None
    retry_after_s: int | None = None


def _to_event(record: ResultRecord) -> KitEvent:
    return {
        "eventId": record.event_id,
        "type": EVENT_TYPE,
        "exerciseId": record.exercise_id,
        "occurredAt": record.occurred_at,
        "localDate": record.local_date,
        "kitVersion": record.kit_version,
        "usedHint": record.used_hint,
    }


_EMPTY_BODY_BYTES = len(encode_body({"events": []}))


def _event_size(event: KitEvent) -> int:
    return len(encode_body(event_to_json(event)))


# Greedy split; the running size matches the compact body: one comma between events.
def _batches(events: Sequence[KitEvent]) -> list[list[KitEvent]]:
    batches: list[list[KitEvent]] = []
    current: list[KitEvent] = []
    size = _EMPTY_BODY_BYTES
    for event in events:
        added = _event_size(event) + (1 if current else 0)
        too_many = len(current) + 1 > MAX_EVENTS_PER_REQUEST
        if current and (too_many or size + added > CHUNK_BODY_BYTES):
            batches.append(current)
            current = []
            size = _EMPTY_BODY_BYTES
            added -= 1
        current.append(event)
        size += added
    if current:
        batches.append(current)
    return batches


def _single_body_size(event: KitEvent) -> int:
    return _EMPTY_BODY_BYTES + _event_size(event)


def _in_send_order(records: Sequence[ResultRecord]) -> list[ResultRecord]:
    # Offsets differ between records, so order by the instant, not the text.
    return sorted(
        records,
        key=lambda record: (
            record.reason == REFUSED_SMALL_REASON,
            datetime.fromisoformat(record.occurred_at),
            record.run_seq,
        ),
    )


def _apply(store: StateStore, accepted: Accepted, report: SendReport) -> int:
    updates: dict[str, tuple[Delivery, str | None]] = {}
    finals = 0
    for outcome in accepted.outcomes:
        if outcome is None:
            continue
        if outcome.final:
            updates[outcome.event_id] = (outcome.status, outcome.reason)
            report.final[outcome.status] = report.final.get(outcome.status, 0) + 1
            finals += 1
        else:
            # Still retryable (rejected/future): stays queued, the reason is shown.
            updates[outcome.event_id] = ("pending", outcome.reason)
    apply_outcomes(store, updates)
    if accepted.kit_update_required:
        report.kit_update_required = True
    return finals


def _stop_for(
    result: InvalidKey | RateLimited | Unavailable | ProtocolFailure,
    report: SendReport,
) -> None:
    match result:
        case InvalidKey():
            report.stop = "invalid-key"
        case RateLimited(retry_after_s=retry_after_s):
            report.stop = "rate-limited"
            report.retry_after_s = retry_after_s
        case Unavailable():
            report.stop = "unavailable"
        case ProtocolFailure():
            report.stop = "protocol-error"


def _send_batches(
    api: KitApi, key: str, events: list[KitEvent], store: StateStore, report: SendReport
) -> int:
    finals = 0
    attempted: set[str] = set()
    queue = deque(_batches(events))
    while queue:
        batch = queue.popleft()
        attempted.update(event["eventId"] for event in batch)
        report.attempted = len(attempted)
        result = api.post_events(key, batch)
        if isinstance(result, Accepted):
            finals += _apply(store, result, report)
            continue
        if isinstance(result, TooLarge):
            if len(batch) == 1:
                event = batch[0]
                # A 413 for an event that fits the server limit comes from a proxy or a
                # passing fault, so it and everything not sent yet stay queued for the
                # next send. Going on would split every batch down to single events
                # against a proxy that refuses them all. Only a truly oversized event
                # is dropped for good.
                if _single_body_size(event) <= SERVER_BODY_BYTES:
                    mark_refused_alone(store, event["eventId"], REFUSED_SMALL_REASON)
                    report.refused_small += 1 + sum(len(rest) for rest in queue)
                    return finals
                if apply_outcomes(store, {event["eventId"]: TOO_LARGE_OUTCOME}) == 1:
                    report.final["rejected"] = report.final.get("rejected", 0) + 1
                    finals += 1
                continue
            middle = len(batch) // 2
            queue.extendleft([batch[middle:], batch[:middle]])
            continue
        _stop_for(result, report)
        return finals
    return finals


# The whole send runs under the send lock: a parallel `send`, the send after `check`,
# `link` and `unlink` wait (on_wait tells the learner), so an event is never sent by one
# command while another drops it with --skip-refused, the queue is read only after the
# other send applied its answers, and the key cannot change during a send.
# --skip-refused acts on the link and the marked event of the command's first read
# (refused_skip_target): a relink, or a mark that moved to another event, while it
# waited for the lock stops it before anything is dropped or sent.
def send_pending(
    store: StateStore,
    api: KitApi | None,
    home: Path,
    *,
    skip: SkipTarget | None = None,
    on_wait: Callable[[], None] | None = None,
) -> SendReport:
    waited = False

    def note_wait() -> None:
        nonlocal waited
        waited = True
        if on_wait is not None:
            on_wait()

    with store.send_lock(note_wait):
        report = _send_locked(store, api, home, skip=skip)
    report.waited = waited
    return report


def refused_skip_target(state: State) -> SkipTarget:
    return skip_target(state, REFUSED_SMALL_REASON)


# skip is set only for --skip-refused.
def _send_locked(
    store: StateStore, api: KitApi | None, home: Path, *, skip: SkipTarget | None
) -> SendReport:
    snapshot = send_snapshot(store)
    if snapshot is None:
        return SendReport(foreign=foreign_pending_count(store, None), stop="not-linked")
    report = SendReport(
        kept=len(snapshot.events),
        foreign=foreign_pending_count(store, snapshot.owner),
        other_origin=snapshot.other_origin,
    )
    if skip is not None and (snapshot.link_generation, snapshot.owner) != (
        skip.link_generation,
        skip.owner,
    ):
        report.stop = "link-changed"
        return report
    try:
        key = read_key(home)
    except ValueError:
        key = None
    # A relink between the snapshot and this read would send owner A's events with
    # owner B's key; the server credits whoever owns the key, so nothing is sent.
    if key is None or key_fingerprint(key) != snapshot.fingerprint:
        report.stop = "key-mismatch"
        return report
    if api is None:
        report.stop = "not-configured"
        return report
    # The key was issued by the site it was linked against; another site, even one
    # the learner configured later, must never see it or that owner's events.
    if not link_origin_matches(snapshot.origin, api.origin):
        report.stop = "origin-mismatch"
        return report
    records = snapshot.events
    if skip is not None:
        # Only after every check above passed, so a send that cannot run drops nothing.
        skipped = skip_marked(store, skip, REFUSED_SMALL_REASON, SKIPPED_OUTCOME)
        if isinstance(skipped, str):
            report.stop = skipped
            return report
        report.skipped = skipped
        records = [r for r in records if r.reason != REFUSED_SMALL_REASON]
    events = [_to_event(record) for record in _in_send_order(records)]
    finals = _send_batches(api, key, events, store, report)
    report.kept = len(events) - finals
    return report
