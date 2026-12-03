import errno
import fcntl
import json
import os
import re
import secrets
import stat
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal, cast

# Schema 2 replaced hintsUsed with hints and added origin to link history. The kit was
# never published with schema 1, so an old file is refused (repair-state), not migrated.
STATE_SCHEMA = 2
STATE_FILE = "state.json"
LOCK_FILE = "state.lock"
# Held for a whole send, so two commands never send or drop the same events at once.
SEND_LOCK_FILE = "send.lock"
BACKUP_PREFIX = f"{STATE_FILE}.bak-"
# What _write_backup produces: a UTC stamp and, after a clash, a suffix from 2 up.
_BACKUP_NAME = re.compile(
    re.escape(BACKUP_PREFIX) + r"[0-9]{8}T[0-9]{6}Z(?:-(?:[2-9]|[1-9][0-9]+))?"
)
STATE_TEMP_PREFIX = ".state."
TEMP_SUFFIX = ".tmp"
_STATE_TEMP_NAME = re.compile(
    re.escape(STATE_TEMP_PREFIX) + r"[0-9a-f]{16}" + re.escape(TEMP_SUFFIX)
)
REPAIR_COMMAND = "pycourse repair-state"

_DIR_MODE = 0o700
_FILE_MODE = 0o600
_SHARED_BITS = 0o077
_HOME_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
_SERVICE_FLAGS = os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
_INSTALL_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")

# "skipped" is local only: the learner dropped the event with `send --skip-refused`,
# so it never reached the server.
Delivery = Literal[
    "pending", "stored", "duplicate", "unknown-exercise", "rejected", "skipped"
]
_DELIVERIES: frozenset[str] = frozenset(
    {"pending", "stored", "duplicate", "unknown-exercise", "rejected", "skipped"}
)
# Neither was counted by the server, so another pass of the same day may replace it.
_UNCOUNTED: frozenset[str] = frozenset({"rejected", "skipped"})


class StoreError(Exception):
    pass


# PYCOURSE_HOME is not an absolute path; often "~/..." inside quotes, where the shell
# does not expand the tilde.
class RelativeHome(StoreError):
    pass


# The settings folder is a symbolic link, not a folder, someone else's, or writable
# by other users: anything read from it could have been planted (CLI exit code 3).
class UnsafeHome(StoreError):
    pass


# The settings folder was readable by other users and could not be made private.
class HomeNotPrivate(StoreError):
    pass


# The owner's own mode bits (0111, say) keep the kit from opening the folder.
class HomeUnreadable(StoreError):
    pass


# A folder named in PYCOURSE_HOME that other users can read or enter. It may belong
# to other programs too, so the kit refuses it instead of changing its mode.
class HomeShared(StoreError):
    pass


# A check started before `repair-state` cannot be attributed safely: the link history
# it was measured against is gone, so its result is refused instead of guessed.
class StaleRunTicket(StoreError):
    pass


# The file is intact but uses another schema; the CLI names the version found.
class StateSchemaMismatch(StoreError):
    def __init__(self, path: Path, schema: int, detail: str) -> None:
        self.schema = schema
        super().__init__(_damaged_text(path, detail))


class OlderStateSchema(StateSchemaMismatch):
    pass


class NewerStateSchema(StateSchemaMismatch):
    pass


class _InvalidStateError(Exception):
    pass


# The new state file already replaced the old one; only syncing the folder failed, so
# the change may still be lost if the computer stops right now. An OSError, so callers
# that do not tell it apart handle it like any other write failure.
class StateNotSynced(OSError):
    pass


@dataclass
class ResultRecord:
    event_id: str
    run_seq: int
    link_gen_at_start: int
    owner: str | None
    # The site the owner was linked against; None while the record is unowned.
    origin: str | None
    exercise_id: str
    occurred_at: str
    local_date: str
    kit_version: str
    used_hint: bool
    delivery: Delivery
    reason: str | None


@dataclass(frozen=True)
class LinkEntry:
    generation: int
    owner: str
    origin: str


# Hints are counted per account (owner and site); unowned ones go to the next link.
# count is the number of authored hints shown and picks the next one; tutor counts
# hints the tutor gave (`hint --mark-only`), which mark the result but use none up.
@dataclass
class HintCount:
    owner: str | None
    origin: str | None
    exercise_id: str
    count: int
    tutor: int = 0


# Consent to the tutor notice is given per account (owner and site), or by the
# unlinked device; another account sees it again, and an unlink drops the consent of
# the unlinked device, so the device after an unlink sees it again too.
@dataclass(frozen=True)
class TutorConsent:
    owner: str | None
    origin: str | None
    at: str


@dataclass
class State:
    install_id: str
    state_epoch: str
    locale: str | None = None
    tutor_consents: list[TutorConsent] = field(default_factory=list[TutorConsent])
    run_counter: int = 0
    linked_owner: str | None = None
    linked_login: str | None = None
    key_fingerprint: str | None = None
    # A link without an origin is never trusted: the device must be linked again.
    linked_origin: str | None = None
    link_generation: int = 0
    link_history: list[LinkEntry] = field(default_factory=list[LinkEntry])
    hints: list[HintCount] = field(default_factory=list[HintCount])
    results: list[ResultRecord] = field(default_factory=list[ResultRecord])


@dataclass(frozen=True)
class RunTicket:
    install_id: str
    run_seq: int
    owner_at_start: str | None
    origin_at_start: str | None
    link_gen_at_start: int
    state_epoch: str
    # Read under the same lock as the run number, so a link that moves guest hints to
    # the account cannot fall between the two reads.
    used_hint: bool = False


@dataclass(frozen=True)
class SendSnapshot:
    owner: str
    fingerprint: str
    origin: str | None
    link_generation: int
    events: list[ResultRecord]
    # Pending records of the same owner made for another site: never sent here.
    other_origin: int


def home_is_explicit(env: Mapping[str, str]) -> bool:
    return bool(env.get("PYCOURSE_HOME"))


def resolve_home(env: Mapping[str, str]) -> Path:
    explicit = env.get("PYCOURSE_HOME")
    if explicit:
        path = Path(explicit)
        if not path.is_absolute():
            raise RelativeHome(
                f"PYCOURSE_HOME must be an absolute path, got: {explicit}"
            )
        return path
    xdg = env.get("XDG_CONFIG_HOME")
    if xdg and Path(xdg).is_absolute():
        return Path(xdg) / "python-course"
    user_home = env.get("HOME")
    base = Path(user_home) if user_home else Path.home()
    return base / ".config" / "python-course"


def _new_state() -> State:
    return State(install_id=secrets.token_hex(16), state_epoch=secrets.token_hex(16))


# Never include file content: it may hold data the learner did not mean to show.
def _damaged_text(path: Path, detail: str) -> str:
    return (
        f"{path}: {detail}; run `{REPAIR_COMMAND}` to move it aside and start a new one"
    )


def _damaged(path: Path, detail: str) -> StoreError:
    return StoreError(_damaged_text(path, detail))


def _get(data: Mapping[str, object], key: str) -> object:
    if key not in data:
        raise _InvalidStateError(f"missing field {key}")
    return data[key]


def _as_mapping(value: object, what: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise _InvalidStateError(f"{what} must be an object")
    raw = cast("dict[object, object]", value)
    if not all(isinstance(key, str) for key in raw):
        raise _InvalidStateError(f"{what} keys must be strings")
    return cast("dict[str, object]", raw)


def _as_list(value: object, what: str) -> list[object]:
    if not isinstance(value, list):
        raise _InvalidStateError(f"{what} must be a list")
    return cast("list[object]", value)


def _as_int(value: object, what: str) -> int:
    # bool is a subclass of int, so it is rejected explicitly.
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise _InvalidStateError(f"{what} must be a non-negative integer")
    return value


def _as_str(value: object, what: str) -> str:
    if not isinstance(value, str):
        raise _InvalidStateError(f"{what} must be a string")
    return value


def _as_opt_str(value: object, what: str) -> str | None:
    return None if value is None else _as_str(value, what)


def _int(data: Mapping[str, object], key: str) -> int:
    return _as_int(_get(data, key), key)


def _str(data: Mapping[str, object], key: str) -> str:
    return _as_str(_get(data, key), key)


def _opt_str(data: Mapping[str, object], key: str) -> str | None:
    return _as_opt_str(_get(data, key), key)


def _parse_delivery(value: object) -> Delivery:
    text = _as_str(value, "delivery")
    if text not in _DELIVERIES:
        raise _InvalidStateError("unknown delivery value")
    return cast("Delivery", text)


def _parse_record(value: object) -> ResultRecord:
    data = _as_mapping(value, "result")
    used_hint = _get(data, "usedHint")
    if not isinstance(used_hint, bool):
        raise _InvalidStateError("usedHint must be a boolean")
    occurred_at = _str(data, "occurredAt")
    try:
        moment = datetime.fromisoformat(occurred_at)
    except ValueError as error:
        raise _InvalidStateError("occurredAt must be an ISO date-time") from error
    if moment.tzinfo is None:
        raise _InvalidStateError("occurredAt must carry an offset")
    return ResultRecord(
        event_id=_str(data, "eventId"),
        run_seq=_int(data, "runSeq"),
        link_gen_at_start=_int(data, "linkGenAtStart"),
        owner=_opt_str(data, "owner"),
        origin=_opt_str(data, "origin"),
        exercise_id=_str(data, "exerciseId"),
        occurred_at=occurred_at,
        local_date=_str(data, "localDate"),
        kit_version=_str(data, "kitVersion"),
        used_hint=used_hint,
        delivery=_parse_delivery(_get(data, "delivery")),
        reason=_opt_str(data, "reason"),
    )


def _parse_link_entry(value: object) -> LinkEntry:
    data = _as_mapping(value, "linkHistory entry")
    return LinkEntry(
        generation=_int(data, "generation"),
        owner=_str(data, "owner"),
        origin=_str(data, "origin"),
    )


def _parse_hint(value: object) -> HintCount:
    data = _as_mapping(value, "hints entry")
    return HintCount(
        owner=_opt_str(data, "owner"),
        origin=_opt_str(data, "origin"),
        exercise_id=_str(data, "exerciseId"),
        count=_int(data, "count"),
        # Optional, so a file written before tutor hints were counted apart still reads.
        tutor=_as_int(data.get("tutor", 0), "tutor"),
    )


def _parse_consent(value: object) -> TutorConsent:
    data = _as_mapping(value, "tutorConsents entry")
    return TutorConsent(
        owner=_opt_str(data, "owner"),
        origin=_opt_str(data, "origin"),
        at=_str(data, "at"),
    )


def _parse_state(data: Mapping[str, object]) -> State:
    install_id = _str(data, "installId")
    if not _INSTALL_ID_PATTERN.fullmatch(install_id):
        raise _InvalidStateError("installId has a wrong format")
    state_epoch = _str(data, "stateEpoch")
    if not _INSTALL_ID_PATTERN.fullmatch(state_epoch):
        raise _InvalidStateError("stateEpoch has a wrong format")
    return State(
        install_id=install_id,
        state_epoch=state_epoch,
        locale=_opt_str(data, "locale"),
        # The privacy notice revokes consent by deleting this field.
        tutor_consents=[
            _parse_consent(item)
            for item in _as_list(data.get("tutorConsents", []), "tutorConsents")
        ],
        run_counter=_int(data, "runCounter"),
        linked_owner=_opt_str(data, "linkedOwner"),
        linked_login=_opt_str(data, "linkedLogin"),
        key_fingerprint=_opt_str(data, "keyFingerprint"),
        linked_origin=_opt_str(data, "linkedOrigin"),
        link_generation=_int(data, "linkGeneration"),
        link_history=[
            _parse_link_entry(item)
            for item in _as_list(_get(data, "linkHistory"), "linkHistory")
        ],
        hints=[_parse_hint(item) for item in _as_list(_get(data, "hints"), "hints")],
        results=[
            _parse_record(item) for item in _as_list(_get(data, "results"), "results")
        ],
    )


def _record_to_json(record: ResultRecord) -> dict[str, object]:
    return {
        "eventId": record.event_id,
        "runSeq": record.run_seq,
        "linkGenAtStart": record.link_gen_at_start,
        "owner": record.owner,
        "origin": record.origin,
        "exerciseId": record.exercise_id,
        "occurredAt": record.occurred_at,
        "localDate": record.local_date,
        "kitVersion": record.kit_version,
        "usedHint": record.used_hint,
        "delivery": record.delivery,
        "reason": record.reason,
    }


def _state_to_json(state: State) -> dict[str, object]:
    return {
        "schema": STATE_SCHEMA,
        "installId": state.install_id,
        "stateEpoch": state.state_epoch,
        "locale": state.locale,
        "tutorConsents": [
            {"owner": consent.owner, "origin": consent.origin, "at": consent.at}
            for consent in state.tutor_consents
        ],
        "runCounter": state.run_counter,
        "linkedOwner": state.linked_owner,
        "linkedLogin": state.linked_login,
        "keyFingerprint": state.key_fingerprint,
        "linkedOrigin": state.linked_origin,
        "linkGeneration": state.link_generation,
        "linkHistory": [
            {
                "generation": entry.generation,
                "owner": entry.owner,
                "origin": entry.origin,
            }
            for entry in state.link_history
        ],
        "hints": [
            {
                "owner": hint.owner,
                "origin": hint.origin,
                "exerciseId": hint.exercise_id,
                "count": hint.count,
                "tutor": hint.tutor,
            }
            for hint in state.hints
        ],
        "results": [_record_to_json(record) for record in state.results],
    }


# Only folders created here are made private: an existing folder keeps its mode here;
# check_home tightens or refuses it before any command uses it.
def ensure_private_dir(path: Path) -> None:
    missing: list[Path] = []
    current = path
    while not current.exists():
        missing.append(current)
        if current.parent == current:
            break
        current = current.parent
    for folder in reversed(missing):
        try:
            os.mkdir(folder, _DIR_MODE)
        except FileExistsError:
            # Another process won the race; that folder is not ours to change.
            continue
        # mkdir applies the umask, which may drop the owner's own bits.
        folder.chmod(_DIR_MODE)
    if not path.is_dir():
        raise NotADirectoryError(errno.ENOTDIR, "not a folder", str(path))


def _home_problem(info: os.stat_result) -> str | None:
    if stat.S_ISLNK(info.st_mode):
        return "it is a symbolic link"
    if not stat.S_ISDIR(info.st_mode):
        return "it is not a folder"
    if info.st_uid != os.geteuid():
        return "it belongs to another user"
    if stat.S_IMODE(info.st_mode) & (stat.S_IWGRP | stat.S_IWOTH):
        return "other users can write to it"
    return None


# A missing folder is safe: it is created private on first use. A folder other users
# can only read or enter (restored from a backup as 0755, say) is made private and
# True is returned, but only when the kit chose it (may_tighten): a folder named in
# PYCOURSE_HOME is refused instead. One other users can write to stays refused, since
# anything in it could have been planted.
def check_home(home: Path, *, may_tighten: bool = True) -> bool:
    try:
        info = os.lstat(home)
    except FileNotFoundError:
        return False
    problem = _home_problem(info)
    if problem is not None:
        raise UnsafeHome(f"{home}: {problem}")
    shared = stat.S_IMODE(info.st_mode) & _SHARED_BITS != 0
    if shared and not may_tighten:
        raise HomeShared(f"{home}: other users can read or enter it")
    # Opened even when nothing needs fixing, so a folder the owner cannot read (0111,
    # say) is reported here and not as a crash inside a command.
    try:
        fd = _open_home(home)
    except UnsafeHome:
        raise
    except OSError as error:
        raise HomeUnreadable(f"{home}: it could not be opened") from error
    try:
        if shared:
            os.fchmod(fd, _DIR_MODE)
    except OSError as error:
        raise HomeNotPrivate(f"{home}: it could not be made private") from error
    finally:
        os.close(fd)
    return shared


def is_backup_name(name: str) -> bool:
    return _BACKUP_NAME.fullmatch(name) is not None


def is_state_temp_name(name: str) -> bool:
    return _STATE_TEMP_NAME.fullmatch(name) is not None


# The checked descriptor, not the path, is used from here on, so the folder cannot
# be swapped for another one between the check and the file access.
def _open_home(home: Path) -> int:
    try:
        fd = os.open(home, _HOME_FLAGS)
    except OSError as error:
        if error.errno in (errno.ELOOP, errno.ENOTDIR):
            raise UnsafeHome(f"{home}: it is a symbolic link") from error
        raise
    try:
        problem = _home_problem(os.fstat(fd))
    except BaseException:
        os.close(fd)
        raise
    if problem is not None:
        os.close(fd)
        raise UnsafeHome(f"{home}: {problem}")
    return fd


# O_NONBLOCK keeps a planted FIFO from blocking the open; only regular files pass.
def _open_service(
    dir_fd: int, name: str, flags: int, home: Path, mode: int = _FILE_MODE
) -> int:
    try:
        fd = os.open(name, flags | _SERVICE_FLAGS, mode, dir_fd=dir_fd)
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise UnsafeHome(f"{home / name}: it is a symbolic link") from error
        raise
    try:
        info = os.fstat(fd)
    except BaseException:
        os.close(fd)
        raise
    if not stat.S_ISREG(info.st_mode):
        os.close(fd)
        raise UnsafeHome(f"{home / name}: it is not a regular file")
    return fd


def _read_service(dir_fd: int, name: str, home: Path) -> bytes | None:
    try:
        fd = _open_service(dir_fd, name, os.O_RDONLY, home)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as handle:
        if stat.S_IMODE(os.fstat(fd).st_mode) != _FILE_MODE:
            os.fchmod(fd, _FILE_MODE)
        return handle.read()


def _write_new(dir_fd: int, name: str, payload: bytes, home: Path) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = _open_service(dir_fd, name, flags, home)
    with os.fdopen(fd, "wb") as handle:
        handle.write(payload)
        handle.flush()
        # The umask may have dropped the owner's own bits at creation.
        os.fchmod(fd, _FILE_MODE)
        os.fsync(fd)


class StateStore:
    def __init__(self, home: Path) -> None:
        self.home = home
        self.state_path = home / STATE_FILE
        self.lock_path = home / LOCK_FILE

    # Yields the descriptor of the checked settings folder; every file inside it is
    # opened relative to that descriptor and never through a symbolic link.
    @contextmanager
    def _locked(
        self,
        operation: int,
        lock_name: str = LOCK_FILE,
        on_wait: Callable[[], None] | None = None,
    ) -> Generator[int]:
        ensure_private_dir(self.home)
        dir_fd = _open_home(self.home)
        try:
            fd = _open_service(dir_fd, lock_name, os.O_RDWR | os.O_CREAT, self.home)
            try:
                os.fchmod(fd, _FILE_MODE)
                if on_wait is None:
                    fcntl.flock(fd, operation)
                else:
                    try:
                        fcntl.flock(fd, operation | fcntl.LOCK_NB)
                    except BlockingIOError:
                        on_wait()
                        fcntl.flock(fd, operation)
                yield dir_fd
            finally:
                # Closing the descriptor releases the flock.
                os.close(fd)
        finally:
            os.close(dir_fd)

    # Held around a whole send, requests included; the state lock is still taken
    # only for short reads and writes inside it, always after this one. on_wait runs
    # once when another command holds it, before this one waits for it.
    @contextmanager
    def send_lock(self, on_wait: Callable[[], None]) -> Generator[None]:
        with self._locked(fcntl.LOCK_EX, SEND_LOCK_FILE, on_wait):
            yield

    def _load(self, dir_fd: int) -> State | None:
        payload = _read_service(dir_fd, STATE_FILE, self.home)
        if payload is None:
            return None
        try:
            raw: object = json.loads(payload)
        # A deeply nested file makes the parser hit the recursion limit.
        except (ValueError, UnicodeDecodeError, RecursionError) as error:
            raise _damaged(
                self.state_path, "the state file is not valid JSON"
            ) from error
        try:
            data = _as_mapping(raw, "state")
            schema = _int(data, "schema")
        except _InvalidStateError as error:
            raise _damaged(
                self.state_path, "the state file has no valid schema"
            ) from error
        if schema > STATE_SCHEMA:
            raise NewerStateSchema(
                self.state_path,
                schema,
                f"the state file uses newer schema {schema}; update the kit",
            )
        if 1 <= schema < STATE_SCHEMA:
            raise OlderStateSchema(
                self.state_path,
                schema,
                f"the state file uses older schema {schema} of a previous kit",
            )
        if schema != STATE_SCHEMA:
            raise _damaged(
                self.state_path, f"the state file uses unknown schema {schema}"
            )
        try:
            return _parse_state(data)
        except _InvalidStateError as error:
            raise _damaged(
                self.state_path, f"the state file is damaged ({error})"
            ) from error

    def _save(self, state: State, dir_fd: int) -> None:
        payload = (json.dumps(_state_to_json(state), indent=2) + "\n").encode("utf-8")
        temp_name = f"{STATE_TEMP_PREFIX}{secrets.token_hex(8)}{TEMP_SUFFIX}"
        try:
            _write_new(dir_fd, temp_name, payload, self.home)
            os.replace(temp_name, STATE_FILE, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
        except BaseException:
            with suppress(FileNotFoundError):
                os.unlink(temp_name, dir_fd=dir_fd)
            raise
        try:
            os.fsync(dir_fd)
        except OSError as error:
            raise StateNotSynced(error.errno, error.strerror) from error

    def read(self) -> State:
        with self._locked(fcntl.LOCK_SH) as dir_fd:
            return self._load(dir_fd) or _new_state()

    # The file is written only when the block exits without an exception.
    @contextmanager
    def update(self) -> Generator[State]:
        with self._locked(fcntl.LOCK_EX) as dir_fd:
            state = self._load(dir_fd) or _new_state()
            yield state
            self._save(state, dir_fd)

    # Like update, but the caller saves the state itself and can still act under the
    # same lock when the save fails.
    @contextmanager
    def update_manually(self) -> Generator[tuple[State, Callable[[], None]]]:
        with self._locked(fcntl.LOCK_EX) as dir_fd:
            state = self._load(dir_fd) or _new_state()
            yield state, lambda: self._save(state, dir_fd)

    def ensure_install_id(self) -> str:
        with self.update() as state:
            return state.install_id

    # Only hints of the account the run starts under count, never another learner's.
    def allocate_run(self, exercise_id: str | None = None) -> RunTicket:
        with self.update() as state:
            state.run_counter += 1
            owner, origin = state.linked_owner, state.linked_origin
            used_hint = (
                exercise_id is not None
                and hints_of(state, owner, origin).get(exercise_id, 0) > 0
            )
            return RunTicket(
                install_id=state.install_id,
                run_seq=state.run_counter,
                owner_at_start=owner,
                origin_at_start=origin,
                link_gen_at_start=state.link_generation,
                state_epoch=state.state_epoch,
                used_hint=used_hint,
            )

    # Keeps installId and runCounter when readable so new event ids never repeat.
    def repair(self, now: datetime) -> Path:
        with self._locked(fcntl.LOCK_EX) as dir_fd:
            original = _read_service(dir_fd, STATE_FILE, self.home)
            if original is None:
                raise StoreError(
                    f"{self.state_path}: nothing to repair, the file does not exist"
                )
            try:
                self._load(dir_fd)
            except UnsafeHome:
                raise
            except StoreError:
                pass
            else:
                raise StoreError(
                    f"{self.state_path}: nothing to repair, the file is valid"
                )
            fresh = _new_state()
            _recover_ids(original, fresh)
            backup = self._write_backup(original, now, dir_fd)
            self._save(fresh, dir_fd)
            return backup

    def _write_backup(self, payload: bytes, now: datetime, dir_fd: int) -> Path:
        stamp = now.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
        base = f"{BACKUP_PREFIX}{stamp}"
        attempt = 1
        while True:
            name = base if attempt == 1 else f"{base}-{attempt}"
            try:
                _write_new(dir_fd, name, payload, self.home)
            except FileExistsError:
                attempt += 1
                continue
            return self.home / name


def _recover_ids(original: bytes, fresh: State) -> None:
    try:
        raw: object = json.loads(original)
    except ValueError, UnicodeDecodeError, RecursionError:
        return
    if not isinstance(raw, dict):
        return
    data = cast("dict[str, object]", raw)
    install_id = data.get("installId")
    if isinstance(install_id, str) and _INSTALL_ID_PATTERN.fullmatch(install_id):
        fresh.install_id = install_id
    counter = data.get("runCounter")
    if isinstance(counter, int) and not isinstance(counter, bool) and counter >= 0:
        fresh.run_counter = counter


def repair_state(home: Path, now: datetime) -> Path:
    return StateStore(home).repair(now)


_STALE_TICKET = (
    "the local state was reset or changed while this check was running; "
    "the result was not saved, run the check again"
)


# The owner at start wins; an unowned run that saw links before finishing belongs to
# the first link made after its start, never to a later one. Without that history
# entry the owner cannot be proven, so the result is refused.
def _run_account(state: State, ticket: RunTicket) -> tuple[str | None, str | None]:
    if ticket.state_epoch != state.state_epoch:
        raise StaleRunTicket(_STALE_TICKET)
    if ticket.owner_at_start is not None:
        return ticket.owner_at_start, ticket.origin_at_start
    if state.link_generation == ticket.link_gen_at_start:
        return None, None
    wanted = ticket.link_gen_at_start + 1
    for entry in state.link_history:
        if entry.generation == wanted:
            return entry.owner, entry.origin
    raise StaleRunTicket(_STALE_TICKET)


# A finally rejected pass was never counted, so it does not block another pass of the
# same day.
def _same_pass(
    record: ResultRecord, owner: str | None, origin: str | None, other: ResultRecord
) -> bool:
    return (
        record.delivery not in _UNCOUNTED
        and record.owner == owner
        and record.origin == origin
        and record.exercise_id == other.exercise_id
        and record.local_date == other.local_date
    )


def append_result(store: StateStore, ticket: RunTicket, record: ResultRecord) -> bool:
    with store.update() as state:
        owner, origin = _run_account(state, ticket)
        if any(existing.event_id == record.event_id for existing in state.results):
            return False
        # At most one counted pass per account, exercise and local day.
        if any(
            _same_pass(existing, owner, origin, record) for existing in state.results
        ):
            return False
        state.results.append(
            replace(
                record,
                owner=owner,
                origin=origin,
                run_seq=ticket.run_seq,
                link_gen_at_start=ticket.link_gen_at_start,
            )
        )
        return True


def pending(store: StateStore, owner: str) -> list[ResultRecord]:
    return [
        record
        for record in store.read().results
        if record.delivery == "pending" and record.owner == owner
    ]


# Unowned records are not foreign: the next link claims them.
def foreign_pending_count(store: StateStore, owner: str | None) -> int:
    return sum(
        1
        for record in store.read().results
        if record.delivery == "pending"
        and record.owner is not None
        and record.owner != owner
    )


# Records of the linked owner made while that owner was linked to another site.
def other_origin_pending(state: State) -> int:
    if state.linked_owner is None:
        return 0
    return sum(
        1
        for record in state.results
        if record.delivery == "pending"
        and record.owner == state.linked_owner
        and record.origin != state.linked_origin
    )


def _account_hint(
    state: State, owner: str | None, origin: str | None, exercise_id: str
) -> HintCount | None:
    for hint in state.hints:
        if (hint.owner, hint.origin, hint.exercise_id) == (owner, origin, exercise_id):
            return hint
    return None


# All hints used, authored and tutor ones together.
def hints_of(state: State, owner: str | None, origin: str | None) -> dict[str, int]:
    return {
        hint.exercise_id: hint.count + hint.tutor
        for hint in state.hints
        if hint.owner == owner and hint.origin == origin
    }


def _hint_entry(state: State, exercise_id: str) -> HintCount:
    owner, origin = state.linked_owner, state.linked_origin
    hint = _account_hint(state, owner, origin, exercise_id)
    if hint is None:
        hint = HintCount(owner, origin, exercise_id, 0)
        state.hints.append(hint)
    return hint


# Counts one authored hint for the linked account, or for the unlinked device;
# returns the number of authored hints shown before this one.
def add_hint(state: State, exercise_id: str) -> int:
    hint = _hint_entry(state, exercise_id)
    hint.count += 1
    return hint.count - 1


# A hint from the tutor marks the result as made with a hint, but the next authored
# hint stays the same.
def add_tutor_hint(state: State, exercise_id: str) -> None:
    _hint_entry(state, exercise_id).tutor += 1


def consent_of(state: State) -> TutorConsent | None:
    account = (state.linked_owner, state.linked_origin)
    for consent in state.tutor_consents:
        if (consent.owner, consent.origin) == account:
            return consent
    return None


def record_consent(state: State, at: str) -> None:
    owner, origin = state.linked_owner, state.linked_origin
    _drop_consent(state, owner, origin)
    state.tutor_consents.append(TutorConsent(owner, origin, at))


def _claim_hints(state: State, owner: str, origin: str) -> None:
    kept: list[HintCount] = []
    for hint in state.hints:
        if hint.owner is not None:
            kept.append(hint)
            continue
        target = _account_hint(state, owner, origin, hint.exercise_id)
        if target is None:
            kept.append(
                HintCount(owner, origin, hint.exercise_id, hint.count, hint.tutor)
            )
        else:
            target.count += hint.count
            target.tutor += hint.tutor
    state.hints = kept


# The key is written before the state that names it, and the whole link, a rollback
# included, runs under one exclusive state lock: persist_key may remember the previous
# key, and no other link can change key or state before restore_key puts it back.
# The key is restored only when the new state did not replace the old one; when only
# the folder sync failed (StateNotSynced), the new state names the new key, so the key
# stays. Saving the state first would instead leave a fingerprint of a key that may
# never reach the disk.
def record_link(
    store: StateStore,
    owner: str,
    login: str,
    fingerprint: str,
    persist_key: Callable[[], None],
    *,
    restore_key: Callable[[], None],
    origin: str,
) -> int:
    with store.update_manually() as (state, save):
        persist_key()
        try:
            assigned = _apply_link(state, owner, login, fingerprint, origin)
            save()
        except StateNotSynced:
            raise
        except BaseException as error:
            _restore_key(restore_key, error)
            raise
        return assigned


# A failed restore must not hide why the link failed: the save error is the one that
# propagates, with the restore failure added as a note.
def _restore_key(restore_key: Callable[[], None], error: BaseException) -> None:
    try:
        restore_key()
    except Exception as restore_error:
        error.add_note(
            "the previous device key could not be put back: "
            f"{type(restore_error).__name__}: {restore_error}"
        )


def _apply_link(
    state: State, owner: str, login: str, fingerprint: str, origin: str
) -> int:
    state.linked_owner = owner
    state.linked_login = login
    state.key_fingerprint = fingerprint
    state.linked_origin = origin
    state.link_generation += 1
    state.link_history.append(
        LinkEntry(generation=state.link_generation, owner=owner, origin=origin)
    )
    _claim_hints(state, owner, origin)
    # An unowned pass of a day the account already has (passed, unlinked, passed
    # again) is dropped: the account's earlier record is the one already counted.
    kept: list[ResultRecord] = []
    assigned = 0
    for record in state.results:
        if record.owner is None:
            if any(_same_pass(other, owner, origin, record) for other in state.results):
                continue
            record.owner = owner
            record.origin = origin
            assigned += 1
        kept.append(record)
    state.results = kept
    return assigned


@dataclass(frozen=True)
class UnlinkOutcome:
    consent_dropped: bool
    # False when the new state replaced the old one but the folder sync failed.
    synced: bool
    # True when the state is saved unlinked but the key file could not be deleted.
    key_left: bool


# The state is saved before the key file is deleted, both under one exclusive lock: a
# failed save leaves the link and its key as they were, and a key file that outlives a
# saved unlink names no link, so it is only a file to delete, never a link whose key is
# gone. Only the folder sync failing still deletes the key: the new state is in place.
def clear_link(store: StateStore, remove_key: Callable[[], None]) -> UnlinkOutcome:
    with store.update_manually() as (state, save):
        state.linked_owner = None
        state.linked_login = None
        state.key_fingerprint = None
        state.linked_origin = None
        # The device is unlinked again, so the next person at this computer must see
        # the tutor notice even if consent was given before the first link.
        dropped = _drop_consent(state, None, None)
        synced = True
        try:
            save()
        except StateNotSynced:
            synced = False
        try:
            remove_key()
        except OSError:
            return UnlinkOutcome(consent_dropped=dropped, synced=synced, key_left=True)
        return UnlinkOutcome(consent_dropped=dropped, synced=synced, key_left=False)


# The consent of the unlinked device, given with `tutor-consent --accept` before any
# link; returns False and writes nothing when there was none.
def drop_device_consent(store: StateStore) -> bool:
    with store.update_manually() as (state, save):
        if not _drop_consent(state, None, None):
            return False
        save()
        return True


def _drop_consent(state: State, owner: str | None, origin: str | None) -> bool:
    kept = [
        consent
        for consent in state.tutor_consents
        if (consent.owner, consent.origin) != (owner, origin)
    ]
    dropped = len(kept) != len(state.tutor_consents)
    state.tutor_consents = kept
    return dropped


# Withdraws the consent of the linked account and the one the device got before the
# first link, which would apply again after an unlink; returns False when there was
# neither.
def revoke_consent(state: State) -> bool:
    account = _drop_consent(state, state.linked_owner, state.linked_origin)
    device = _drop_consent(state, None, None)
    return account or device


# Only records of the linked owner made for the linked site go out; a link without
# an origin matches no site, so the sender stops before using them.
def send_snapshot(store: StateStore) -> SendSnapshot | None:
    state = store.read()
    if state.linked_owner is None or state.key_fingerprint is None:
        return None
    owner = state.linked_owner
    events = [
        record
        for record in state.results
        if record.delivery == "pending"
        and record.owner == owner
        and record.origin == state.linked_origin
    ]
    return SendSnapshot(
        owner=owner,
        fingerprint=state.key_fingerprint,
        origin=state.linked_origin,
        link_generation=state.link_generation,
        events=events,
        other_origin=other_origin_pending(state),
    )


def apply_outcomes(
    store: StateStore, outcomes: Mapping[str, tuple[Delivery, str | None]]
) -> int:
    with store.update() as state:
        changed = 0
        for record in state.results:
            outcome = outcomes.get(record.event_id)
            if record.delivery != "pending" or outcome is None:
                continue
            delivery, reason = outcome
            if delivery == "pending" and reason == record.reason:
                continue
            record.delivery = delivery
            record.reason = reason
            changed += 1
        return changed


# Only the event refused alone in the latest send of its owner and site keeps the
# mark: a mark left on any other event of that owner and site (refused in an earlier
# send) is cleared, so `send --skip-refused` never drops an event that later went out
# or was never the one refused. Marks of other accounts are left alone: their latest
# send is not this one.
def mark_refused_alone(store: StateStore, event_id: str, reason: str) -> None:
    with store.update() as state:
        target = next(
            (
                record
                for record in state.results
                if record.event_id == event_id and record.delivery == "pending"
            ),
            None,
        )
        if target is None:
            return
        account = (target.owner, target.origin)
        for record in state.results:
            if record.delivery != "pending" or (record.owner, record.origin) != account:
                continue
            if record is target:
                record.reason = reason
            elif record.reason == reason:
                record.reason = None


# What `send --skip-refused` saw at its first read: the link and the events that
# carried the mark then (at most one in practice).
@dataclass(frozen=True)
class SkipTarget:
    owner: str | None
    origin: str | None
    link_generation: int
    event_ids: tuple[str, ...]


SkipConflict = Literal["link-changed", "mark-moved"]


def _marked_ids(
    state: State, owner: str | None, origin: str | None, marked: str
) -> tuple[str, ...]:
    return tuple(
        record.event_id
        for record in state.results
        if record.delivery == "pending"
        and record.owner == owner
        and record.origin == origin
        and record.reason == marked
    )


def skip_target(state: State, marked: str) -> SkipTarget:
    owner, origin = state.linked_owner, state.linked_origin
    return SkipTarget(
        owner=owner,
        origin=origin,
        link_generation=state.link_generation,
        event_ids=_marked_ids(state, owner, origin, marked),
    )


# Drops the marked events only while the device is still linked exactly as the caller
# saw it and the mark still sits on the same events; changes nothing and names the
# conflict otherwise. A mark that is gone (the event went out meanwhile) drops nothing
# and is no conflict. The check and the change share one state lock, so no link or
# other send can fall between them.
def skip_marked(
    store: StateStore,
    target: SkipTarget,
    marked: str,
    outcome: tuple[Delivery, str | None],
) -> int | SkipConflict:
    with store.update() as state:
        linked = (state.linked_owner, state.linked_origin, state.link_generation)
        if linked != (target.owner, target.origin, target.link_generation):
            return "link-changed"
        ids = _marked_ids(state, target.owner, target.origin, marked)
        if not ids:
            return 0
        if set(ids) != set(target.event_ids):
            return "mark-moved"
        skipped = 0
        for record in state.results:
            if record.event_id in ids and record.delivery == "pending":
                record.delivery, record.reason = outcome
                skipped += 1
        return skipped


def stale_pending(store: StateStore, now: datetime, hours: int = 48) -> int:
    limit = timedelta(hours=hours)
    return sum(
        1
        for record in store.read().results
        if record.delivery == "pending"
        and now - datetime.fromisoformat(record.occurred_at) > limit
    )
