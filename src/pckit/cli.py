"""The `pycourse` command line: a thin assembly of the kit modules.

Exit codes are a fixed contract with the tutor commands and scripts; they are listed
as EXIT_* constants.

Every learner-facing line comes from `messages.t`; machine-readable lines such as
`reason: tests-failed` or `ok ...` are printed as is. Warnings and errors go to
stderr, so `status --json` and `where --json` keep stdout parseable.
"""

import argparse
import getpass
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import traceback
import warnings
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import NoReturn

from pckit import __version__
from pckit.api import (
    API_ORIGIN_VARIABLE,
    KIT_CONFIG_FILE,
    ConfigError,
    InvalidKey,
    KitApi,
    ProtocolFailure,
    Unavailable,
    WhoamiOk,
    link_origin_matches,
    resolve_api_origin,
    shown_origin,
)
from pckit.course import (
    INDEX_PATH,
    SOURCE_LOCALE,
    CourseIndexError,
    ExerciseSpec,
    find_exercise,
    find_kit_root,
    load_index,
)
from pckit.guidance import (
    accept_consent,
    mark_hint_used,
    next_hint,
    resolve_locale,
)
from pckit.keyfile import (
    KEY_FILE_NAME,
    KEY_PATTERN,
    KEY_TEMP_PREFIX,
    BrokenGitEntry,
    KeyCheckFailed,
    KeyNotPrivate,
    KeySwap,
    UnsafeLocation,
    ensure_outside_kit,
    find_key_exposure,
    key_fingerprint,
    key_ignore_warning,
    key_path,
    make_key_private,
    redact,
    remove_key,
)
from pckit.messages import LOCALES, MESSAGES, Locale, as_locale, t
from pckit.runner import (
    CheckOutcome,
    WorkPathError,
    checked_work_dir,
    has_tests,
    run_pytest_check,
    start_exercise,
    work_dir_of,
)
from pckit.sender import SendReport, StopReason, refused_skip_target, send_pending
from pckit.store import (
    LOCK_FILE,
    SEND_LOCK_FILE,
    STATE_FILE,
    STATE_SCHEMA,
    TEMP_SUFFIX,
    HomeNotPrivate,
    HomeShared,
    HomeUnreadable,
    NewerStateSchema,
    OlderStateSchema,
    RelativeHome,
    ResultRecord,
    SkipTarget,
    StaleRunTicket,
    State,
    StateNotSynced,
    StateStore,
    StoreError,
    UnsafeHome,
    append_result,
    check_home,
    clear_link,
    consent_of,
    drop_device_consent,
    hints_of,
    home_is_explicit,
    is_backup_name,
    is_state_temp_name,
    other_origin_pending,
    record_link,
    repair_state,
    resolve_home,
    revoke_consent,
)
from pckit.wire import (
    JsonValue,
    build_event,
    event_to_json,
    is_valid_kit_version,
    validate_event,
)

EXIT_OK = 0
EXIT_CHECK_FAILED = 1
EXIT_USAGE = 2
EXIT_SECURITY = 3
EXIT_ENVIRONMENT = 4
EXIT_UNAVAILABLE = 5
EXIT_RELINK = 6
EXIT_CONSENT = 7

DEBUG_VARIABLE = "PYCOURSE_DEBUG"
OFFLINE_VARIABLE = "PYCOURSE_OFFLINE"
PYTHON_VERSION = (3, 15)
# Where the kit root search starts when neither the caller nor the environment names it.
PACKAGE_DIR = Path(__file__).resolve().parent
# Older pending events risk missing the server's 72 hour streak window.
STALE_HOURS = 48
# `git --version` is local and quick; the macOS stub that only offers to install the
# developer tools answers with an error, which is what doctor must catch.
GIT_PROBE_TIMEOUT_S = 15
# Commands that may read or send the device key run the full git exposure check.
_KEY_COMMANDS = frozenset({"check", "link", "send"})

_STOP_CODES: dict[StopReason, int] = {
    "invalid-key": EXIT_RELINK,
    "not-linked": EXIT_RELINK,
    "key-mismatch": EXIT_RELINK,
    "origin-mismatch": EXIT_RELINK,
    "link-changed": EXIT_UNAVAILABLE,
    "mark-moved": EXIT_UNAVAILABLE,
    "rate-limited": EXIT_UNAVAILABLE,
    "unavailable": EXIT_UNAVAILABLE,
    "not-configured": EXIT_UNAVAILABLE,
    "protocol-error": EXIT_ENVIRONMENT,
}


def current_time() -> datetime:
    return datetime.now().astimezone()


# Every line leaves through here, so a device key never reaches either stream.
def _emit(text: str, *, error: bool = False) -> None:
    print(redact(text), file=sys.stderr if error else sys.stdout)


# Raised after the explanation is already printed; carries only the exit code.
class _Exit(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class _Context:
    env: Mapping[str, str]
    home: Path
    store: StateStore
    kit_root: Path
    locale: Locale
    # A tutor command: its output may reach the model provider, so no paths.
    tutor: bool = False

    def say(self, key: str, **params: str | int) -> None:
        _emit(t(key, self.locale, **params))

    def warn(self, key: str, **params: str | int) -> None:
        _emit(t(key, self.locale, **params), error=True)

    def warn_settings(self, key: str, **params: str | int) -> None:
        _warn_settings(key, self.locale, tutor=self.tutor, **params)


@dataclass(frozen=True)
class _Failure:
    reason: str
    tail: str
    case: str | None = None
    # The check could not run at all (exit code 4 instead of 1).
    environment: bool = False


def _pre_lang(argv: Sequence[str]) -> str | None:
    for position, arg in enumerate(argv):
        if arg == "--lang" and position + 1 < len(argv):
            return argv[position + 1]
        if arg.startswith("--lang="):
            return arg.removeprefix("--lang=")
    return None


# The command is needed before argparse runs: the safety checks must happen before
# the saved language is read, and that language is what argparse speaks.
def _pre_command(argv: Sequence[str]) -> str | None:
    skip_value = False
    for arg in argv:
        if skip_value:
            skip_value = False
        elif arg == "--lang":
            skip_value = True
        elif not arg.startswith("-"):
            return arg
    return None


# argparse prints help and exits for -h or --help anywhere before a bare "--", so
# such a call never needs the settings folder.
def _asks_help(argv: Sequence[str]) -> bool:
    for arg in argv:
        if arg == "--":
            return False
        if arg in ("-h", "--help"):
            return True
    return False


# What Claude Code runs before and after consent (see .claude/commands): its output
# may go to the model provider, so diagnostics there never carry a path, which can
# hold the OS user name.
def _is_tutor_call(command: str | None, argv: Sequence[str]) -> bool:
    if command == "tutor-consent":
        return True
    if command == "hint" and "--mark-only" in argv:
        return True
    return command == "status" and "--tutor" in argv


_TUTOR_SETTINGS_KEYS: dict[str, str] = {
    "security.home-tightened": "tutor.home-tightened",
}


def _warn_settings(
    key: str, locale: Locale, *, tutor: bool, **params: str | int
) -> None:
    if tutor:
        key = _TUTOR_SETTINGS_KEYS.get(key, "tutor.settings-problem")
        _emit(t(key, locale), error=True)
        return
    _emit(t(key, locale, **params), error=True)


# Only a readable saved choice counts; a damaged file is reported by the command.
def _stored_locale(store: StateStore) -> str | None:
    if not store.state_path.exists():
        return None
    try:
        return store.read().locale
    except StoreError, OSError:
        return None


# argparse builds its error texts in English; known shapes are retold in the
# learner's language, anything else keeps the original detail inside a local frame.
_USAGE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"invalid choice: (?P<value>.*) \(choose from (?P<choices>.*)\)$"),
        "usage.invalid-choice",
    ),
    (
        re.compile(r"the following arguments are required: (?P<names>.*)$"),
        "usage.required",
    ),
    (re.compile(r"unrecognized arguments: (?P<args>.*)$"), "usage.unrecognized"),
    (
        re.compile(r"^argument (?P<argument>[^:]+): expected one argument$"),
        "usage.expected-value",
    ),
    (
        re.compile(
            r"^argument (?P<argument>[^:]+): not allowed with argument (?P<other>.+)$"
        ),
        "usage.not-allowed-with",
    ),
)
_ENGLISH_USAGE_PREFIX = "usage: "


def _usage_message(message: str, locale: Locale) -> str:
    for pattern, key in _USAGE_PATTERNS:
        found = pattern.search(message)
        if found is not None:
            return t(key, locale, **found.groupdict())
    return t("usage.generic", locale, detail=message)


def _parser_class(locale: Locale) -> type[argparse.ArgumentParser]:
    class LocalizedParser(argparse.ArgumentParser):
        def format_usage(self, formatter: argparse.HelpFormatter | None = None) -> str:
            return self._localized(super().format_usage(formatter))

        def format_help(self, formatter: argparse.HelpFormatter | None = None) -> str:
            return self._localized(super().format_help(formatter))

        def error(self, message: str) -> NoReturn:
            self.print_usage(sys.stderr)
            text = t("usage.error", locale, message=_usage_message(message, locale))
            self.exit(EXIT_USAGE, redact(f"{text}\n{t('usage.see-help', locale)}\n"))

        def _localized(self, text: str) -> str:
            if text.startswith(_ENGLISH_USAGE_PREFIX):
                text = t("help.usage-prefix", locale) + text.removeprefix(
                    _ENGLISH_USAGE_PREFIX
                )
            return redact(text)

    return LocalizedParser


# (name, help key, positional argument, store_true flags with their help keys)
_COMMAND_TABLE: tuple[tuple[str, str, str | None, tuple[tuple[str, str], ...]], ...] = (
    ("check", "help.check", "exercise", (("--offline", "help.offline"),)),
    ("start", "help.start", "exercise", (("--scaffold", "help.scaffold"),)),
    (
        "status",
        "help.status",
        None,
        (("--json", "help.json"), ("--tutor", "help.tutor")),
    ),
    ("where", "help.where", "exercise", (("--json", "help.json"),)),
    ("hint", "help.hint", "exercise", (("--mark-only", "help.mark-only"),)),
    ("link", "help.link", None, ()),
    ("unlink", "help.unlink", None, ()),
    ("repair-state", "help.repair-state", None, ()),
    ("send", "help.send", None, (("--skip-refused", "help.skip-refused"),)),
    ("lang", "help.lang-command", "locale", ()),
    (
        "tutor-consent",
        "help.tutor-consent",
        None,
        (("--accept", "help.accept"), ("--revoke", "help.revoke")),
    ),
    ("doctor", "help.doctor", None, ()),
)


def _build_parser(locale: Locale) -> argparse.ArgumentParser:
    def text(key: str) -> str:
        return t(key, locale)

    # Abbreviations are off: `tutor-consent --a` must not count as `--accept`.
    # argparse's own help and group titles are English, so they are added by hand.
    parser = _parser_class(locale)(
        prog="pycourse",
        description=text("help.description"),
        add_help=False,
        allow_abbrev=False,
        suggest_on_error=False,
        color=False,
    )
    options = parser.add_argument_group(text("help.options"))
    options.add_argument("-h", "--help", action="help", help=text("help.help"))
    options.add_argument("--lang", choices=LOCALES, help=text("help.lang"))
    commands = parser.add_subparsers(
        title=text("help.commands"), dest="command", required=True, metavar="COMMAND"
    )

    for name, help_key, positional, flags in _COMMAND_TABLE:
        sub = commands.add_parser(
            name,
            help=text(help_key),
            description=text(help_key),
            add_help=False,
            allow_abbrev=False,
            suggest_on_error=False,
            color=False,
        )
        arguments = sub.add_argument_group(text("help.arguments"))
        if positional == "exercise":
            arguments.add_argument(
                "exercise", metavar="EXERCISE_ID", help=text("help.exercise-id")
            )
        elif positional == "locale":
            arguments.add_argument("locale", choices=LOCALES, help=text("help.lang"))
        sub_options = sub.add_argument_group(text("help.options"))
        sub_options.add_argument("-h", "--help", action="help", help=text("help.help"))
        # Flags of one command choose between actions, so at most one may be given.
        choice = sub_options.add_mutually_exclusive_group()
        for flag, flag_help in flags:
            choice.add_argument(flag, action="store_true", help=text(flag_help))
    return parser


def _exit_code(stop: SystemExit) -> int:
    if stop.code is None:
        return EXIT_OK
    if isinstance(stop.code, int):
        return stop.code
    return EXIT_USAGE


def _parse(argv: Sequence[str], locale: Locale) -> argparse.Namespace | int:
    try:
        return _build_parser(locale).parse_args(argv)
    except SystemExit as stop:
        return _exit_code(stop)


# Runs before the settings folder is touched in any way, the saved language included:
# a folder inside the kit must not get a lock file or tightened permissions.
def _preflight(
    env: Mapping[str, str],
    home: Path,
    kit_root: Path | None,
    command: str,
    locale: Locale,
    *,
    tutor: bool,
) -> Path | int:
    if sys.version_info[:2] != PYTHON_VERSION:
        version = ".".join(str(part) for part in sys.version_info[:3])
        _emit(t("env.python-version", locale, version=version), error=True)
        return EXIT_ENVIRONMENT
    try:
        root = kit_root if kit_root is not None else find_kit_root(PACKAGE_DIR, env)
    except CourseIndexError:
        _emit(t("env.kit-root-missing", locale), error=True)
        return EXIT_ENVIRONMENT
    try:
        ensure_outside_kit(home, root)
        places = find_key_exposure(root, home) if command in _KEY_COMMANDS else []
    except UnsafeLocation:
        _warn_settings("security.home-inside-kit", locale, tutor=tutor, path=str(home))
        return EXIT_SECURITY
    except BrokenGitEntry as broken:
        _emit(t("env.git-entry-broken", locale, path=str(broken.path)), error=True)
        return EXIT_ENVIRONMENT
    except KeyCheckFailed:
        # The exception text may carry git output or paths, so only the message shows.
        _emit(t("env.key-check-failed", locale), error=True)
        return EXIT_ENVIRONMENT
    if places:
        # Places are already redacted by find_key_exposure; only names are shown.
        _emit(t("security.key-exposed", locale), error=True)
        for place in places:
            _emit(f"  - {place}", error=True)
        _emit(t("security.key-exposed-fix", locale), error=True)
        return EXIT_SECURITY
    return root


def main(argv: Sequence[str] | None = None, kit_root: Path | None = None) -> int:
    env = os.environ
    args_list = list(sys.argv[1:] if argv is None else argv)
    pre_lang = _pre_lang(args_list)
    early_locale = resolve_locale(env, None, pre_lang)
    command = _pre_command(args_list)
    if command not in _COMMANDS or _asks_help(args_list):
        # Help or a usage error: argparse exits before anything reads the settings,
        # so help speaks the language from --lang or the environment only.
        early = _parse(args_list, early_locale)
        if isinstance(early, int):
            return early
        command = str(early.command)
    # Every event carries this version; a value the server rejects would make each
    # passed check fail only after the tests ran, so the kit refuses to start instead.
    if not is_valid_kit_version(__version__):
        _emit(t("env.kit-version", early_locale), error=True)
        return EXIT_ENVIRONMENT
    tutor = _is_tutor_call(command, args_list)
    home_or_problem = _usable_home(env)
    if isinstance(home_or_problem, _HomeProblem):
        return _home_failure(
            home_or_problem,
            env,
            kit_root,
            command,
            args_list,
            early_locale,
            tutor=tutor,
        )
    home = home_or_problem
    root = _preflight(env, home, kit_root, command, early_locale, tutor=tutor)
    if isinstance(root, int):
        return root
    # Checked before anything inside is opened, the saved language included.
    secured = _secure_home(
        home,
        command,
        early_locale,
        explicit=home_is_explicit(env),
        tutor=tutor,
        unusable_key=_home_unusable_key(env),
    )
    if secured is not None:
        return secured
    store = StateStore(home)
    locale = resolve_locale(env, _stored_locale(store), pre_lang)
    args = _parse(args_list, locale)
    if isinstance(args, int):
        return args
    tutor = (
        args.command == "tutor-consent"
        or (args.command == "status" and bool(args.tutor))
        or (args.command == "hint" and bool(args.mark_only))
    )
    if args.command != command:
        # The quick scan missed the parsed command, so its checks run now.
        checked = _preflight(
            env, home, kit_root, str(args.command), locale, tutor=tutor
        )
        if isinstance(checked, int):
            return checked
    context = _Context(
        env=env, home=home, store=store, kit_root=root, locale=locale, tutor=tutor
    )
    return _dispatch(context, args)


@dataclass(frozen=True)
class _HomeProblem:
    key: str
    params: dict[str, str]


# Only resolves the path and looks at it with lstat, which changes nothing, so it is
# safe before the check that the folder lies outside the kit. A missing folder is fine:
# it is created on first use. A file in place of a parent folder, or a parent the user
# cannot enter, is reported here instead of failing later inside a command.
def _usable_home(env: Mapping[str, str]) -> Path | _HomeProblem:
    try:
        home = resolve_home(env)
    except RelativeHome:
        return _HomeProblem("env.home-relative", {})
    try:
        os.lstat(home)
    except FileNotFoundError:
        pass
    except OSError:
        return _HomeProblem(_home_unusable_key(env), {"path": str(home)})
    return home


# Names where the folder came from, so the learner fixes the right setting; the
# order matches resolve_home.
def _home_unusable_key(env: Mapping[str, str]) -> str:
    if home_is_explicit(env):
        return "env.home-unusable"
    xdg = env.get("XDG_CONFIG_HOME")
    if xdg and Path(xdg).is_absolute():
        return "env.home-unusable-xdg"
    return "env.home-unusable-default"


# A tutor command never shows the path (the tutor text points at `status`); doctor
# reports the problem among its checks; every other command stops with exit code 4.
def _home_failure(
    problem: _HomeProblem,
    env: Mapping[str, str],
    kit_root: Path | None,
    command: str,
    argv: Sequence[str],
    locale: Locale,
    *,
    tutor: bool,
) -> int:
    if tutor:
        _emit(t("tutor.settings-problem", locale), error=True)
        return EXIT_ENVIRONMENT
    if command != "doctor":
        _emit(t(problem.key, locale, **problem.params), error=True)
        return EXIT_ENVIRONMENT
    args = _parse(argv, locale)
    if isinstance(args, int):
        return args
    if sys.version_info[:2] != PYTHON_VERSION:
        version = ".".join(str(part) for part in sys.version_info[:3])
        _emit(t("env.python-version", locale, version=version), error=True)
        return EXIT_ENVIRONMENT
    try:
        root = kit_root if kit_root is not None else find_kit_root(PACKAGE_DIR, env)
    except CourseIndexError:
        _emit(t("env.kit-root-missing", locale), error=True)
        return EXIT_ENVIRONMENT
    return _run_doctor(
        root, locale, home_problem=t(problem.key, locale, **problem.params)
    )


# Folder and key permissions are made private before use; what cannot be fixed is
# refused (exit code 3). Only a folder the kit chose is tightened: one named in
# PYCOURSE_HOME (explicit) may be shared with other programs, so it is refused. The
# key is checked only for commands that read it.
def _secure_home(
    home: Path,
    command: str,
    locale: Locale,
    *,
    explicit: bool,
    tutor: bool,
    unusable_key: str,
) -> int | None:
    path = str(home)
    problem: str | None = None
    try:
        if check_home(home, may_tighten=not explicit):
            _warn_settings("security.home-tightened", locale, tutor=tutor, path=path)
    except UnsafeHome:
        problem = "security.home-unsafe"
    except HomeShared:
        problem = "security.home-shared"
    except HomeNotPrivate:
        problem = "security.home-tighten-failed"
    except HomeUnreadable:
        problem = "security.home-unreadable"
    except OSError:
        # The folder changed after _usable_home looked at it.
        _warn_settings(unusable_key, locale, tutor=tutor, path=path)
        return EXIT_ENVIRONMENT
    if problem is not None:
        _warn_settings(problem, locale, tutor=tutor, path=path)
        return EXIT_SECURITY
    if command not in _KEY_COMMANDS:
        return None
    path = str(key_path(home))
    try:
        if make_key_private(home):
            _emit(t("security.key-tightened", locale, path=path), error=True)
    except KeyNotPrivate:
        _emit(t("security.key-tighten-failed", locale, path=path), error=True)
        return EXIT_SECURITY
    return None


def _origin_shown(env: Mapping[str, str]) -> str:
    if API_ORIGIN_VARIABLE in env:
        return shown_origin(env[API_ORIGIN_VARIABLE])
    return f"{KIT_CONFIG_FILE} api_origin"


def _dispatch(ctx: _Context, args: argparse.Namespace) -> int:
    command: str = args.command
    handler = _COMMANDS[command]
    try:
        return handler(ctx, args)
    except _Exit as stop:
        return stop.code
    except StaleRunTicket:
        ctx.warn("check.stale-run")
        return EXIT_ENVIRONMENT
    except UnsafeHome:
        ctx.warn_settings("security.home-unsafe", path=str(ctx.home))
        return EXIT_SECURITY
    except OlderStateSchema as old:
        ctx.warn_settings(
            "state.older-schema",
            file=str(ctx.store.state_path),
            schema=old.schema,
            current=STATE_SCHEMA,
        )
        return EXIT_ENVIRONMENT
    except NewerStateSchema as new:
        ctx.warn_settings(
            "state.newer-schema",
            file=str(ctx.store.state_path),
            schema=new.schema,
            current=STATE_SCHEMA,
        )
        return EXIT_ENVIRONMENT
    except StoreError:
        ctx.warn_settings("state.corrupt", file=str(ctx.store.state_path))
        return EXIT_ENVIRONMENT
    except CourseIndexError:
        ctx.warn("env.index-invalid", file=INDEX_PATH.as_posix())
        return EXIT_ENVIRONMENT
    except ConfigError:
        ctx.warn("env.api-origin", origin=_origin_shown(ctx.env))
        return EXIT_ENVIRONMENT
    except KeyboardInterrupt:
        return 130
    except OSError:
        # A tutor command never shows a path or a traceback, whatever the cause.
        if ctx.tutor:
            ctx.warn_settings("env.home-unusable")
        else:
            ctx.warn("env.unexpected")
            _debug_traceback(ctx)
        return EXIT_ENVIRONMENT
    except Exception:
        ctx.warn("env.unexpected")
        _debug_traceback(ctx)
        return EXIT_ENVIRONMENT


def _warn_key_ignore(ctx: _Context) -> None:
    if key_ignore_warning(ctx.home) is not None:
        ctx.warn("key.not-ignored")


def _find_spec(ctx: _Context, exercise_id: str) -> ExerciseSpec:
    spec = find_exercise(load_index(ctx.kit_root, __version__), exercise_id)
    if spec is None:
        ctx.warn("usage.unknown-exercise", exercise=exercise_id)
        raise _Exit(EXIT_USAGE)
    return spec


def _api_origin(ctx: _Context) -> str | None:
    return resolve_api_origin(ctx.env, ctx.kit_root)


def _api_configured(ctx: _Context) -> bool:
    try:
        return _api_origin(ctx) is not None
    except ConfigError:
        return False


def _stale_count(state: State, now: datetime) -> int:
    limit = timedelta(hours=STALE_HOURS)
    return sum(
        1
        for record in state.results
        if record.delivery == "pending"
        and now - datetime.fromisoformat(record.occurred_at) > limit
    )


# Unowned records are not foreign: the next link claims them.
def _foreign_count(state: State, owner: str | None) -> int:
    return sum(
        1
        for record in state.results
        if record.delivery == "pending"
        and record.owner is not None
        and record.owner != owner
    )


# Counts and the warning come from one snapshot, so they never disagree.
def _warn_stale(ctx: _Context, state: State, now: datetime) -> None:
    count = _stale_count(state, now)
    if count == 0:
        return
    if not _api_configured(ctx):
        ctx.warn("queue.stale.not-configured", count=count)
    elif state.linked_owner is None:
        ctx.warn("queue.stale.not-linked", count=count)


def _warn_stale_now(ctx: _Context) -> None:
    _warn_stale(ctx, ctx.store.read(), current_time())


def _print_report(ctx: _Context, report: SendReport) -> int:
    if report.skipped:
        ctx.say("send.skipped", count=report.skipped)
    if report.attempted > 0:
        ctx.say("send.result", sent=sum(report.final.values()), kept=report.kept)
    elif report.stop is None and not report.skipped:
        ctx.say("send.nothing")
    rejected = report.final.get("rejected", 0)
    if rejected:
        ctx.say("send.rejected", count=rejected)
    unknown = report.final.get("unknown-exercise", 0)
    if unknown:
        ctx.say("send.unknown-exercise", count=unknown)
    if report.kit_update_required:
        ctx.say("kit.update-required")
    if report.refused_small:
        ctx.warn("send.too-large-kept", count=report.refused_small)
    if report.stop is not None:
        ctx.warn(f"send.stop.{report.stop}")
        if report.retry_after_s is not None:
            ctx.warn("send.retry-after", seconds=report.retry_after_s)
    if report.foreign:
        ctx.say("queue.foreign", count=report.foreign)
    if report.other_origin:
        ctx.say("queue.other-origin", count=report.other_origin)
    if report.stop is not None:
        return _STOP_CODES[report.stop]
    # rejected/future answers leave events queued, so the run is not finished.
    return EXIT_OK if report.kept == 0 else EXIT_UNAVAILABLE


def _send(ctx: _Context, origin: str | None, *, skip: SkipTarget | None = None) -> int:
    api = KitApi(origin) if origin is not None else None
    report = send_pending(
        ctx.store,
        api,
        ctx.home,
        skip=skip,
        on_wait=lambda: ctx.warn("send.waiting"),
    )
    return _print_report(ctx, report)


# --- check ---


def _failure_of(outcome: CheckOutcome) -> _Failure | None:
    if outcome.passed:
        return None
    return _Failure(
        outcome.reason, outcome.output_tail, environment=outcome.environment_error
    )


def _run_mcp(ctx: _Context, spec: ExerciseSpec) -> _Failure | None:
    mcp = spec.mcp
    if mcp is None:
        return _Failure("runner-error", f"no MCP section for {spec.id}")
    try:
        work = checked_work_dir(spec, ctx.kit_root)
    except FileNotFoundError:
        return _Failure("work-missing", "")
    except WorkPathError as error:
        return _Failure("runner-error", redact(str(error)))
    # The SDK is heavy and needed only by MCP bosses, so it loads here.
    from pckit.mcp_verify import load_cases, verify_mcp_server

    try:
        cases = load_cases(spec.dir / "cases.json")
    except (OSError, ValueError) as error:
        return _Failure("runner-error", redact(str(error)))
    verdict = verify_mcp_server(mcp.command, work, mcp.tool, cases, mcp.start_timeout_s)
    if verdict.reason == "passed":
        return None
    return _Failure(verdict.reason, verdict.detail, verdict.case)


def _run_check(ctx: _Context, spec: ExerciseSpec) -> _Failure | None:
    if spec.kind == "pytest":
        return _failure_of(run_pytest_check(spec, ctx.kit_root))
    # Without tests/ run_pytest_check reports runner-error, so it runs only with them.
    if has_tests(spec):
        failure = _failure_of(run_pytest_check(spec, ctx.kit_root))
        if failure is not None:
            return failure
    return _run_mcp(ctx, spec)


def _print_failure(ctx: _Context, spec: ExerciseSpec, failure: _Failure) -> None:
    if failure.tail.strip():
        ctx.say("check.output-tail")
        _emit(failure.tail)
    ctx.say("check.failed", exercise=spec.id)
    _emit(f"reason: {failure.reason}")
    ctx.say(
        f"reason.{failure.reason}",
        exercise=spec.id,
        path=work_dir_of(spec, ctx.kit_root).relative_to(ctx.kit_root).as_posix(),
        tool=spec.mcp.tool if spec.mcp is not None else "",
        case=failure.case or "-",
    )
    ctx.say("check.next-hint", exercise=spec.id)


def _send_after_check(ctx: _Context, offline: bool) -> None:
    if offline or ctx.store.read().linked_owner is None:
        return
    if not key_path(ctx.home).exists():
        return
    try:
        origin = _api_origin(ctx)
    except ConfigError:
        ctx.warn("env.api-origin", origin=_origin_shown(ctx.env))
        return
    if origin is None:
        return
    # The exit code of check depends only on the check itself: the pass is already
    # saved and stays queued, so any send crash is only a warning.
    try:
        _send(ctx, origin)
    except Exception:
        ctx.warn("check.send-failed")
        _debug_traceback(ctx)


def _cmd_check(ctx: _Context, args: argparse.Namespace) -> int:
    exercise_id: str = args.exercise
    offline = bool(args.offline) or ctx.env.get(OFFLINE_VARIABLE) == "1"
    _warn_key_ignore(ctx)
    spec = _find_spec(ctx, exercise_id)
    ticket = ctx.store.allocate_run(spec.id)
    started_at = current_time()
    used_hint = ticket.used_hint
    failure = _run_check(ctx, spec)
    if failure is not None:
        _print_failure(ctx, spec, failure)
        _warn_stale_now(ctx)
        return EXIT_ENVIRONMENT if failure.environment else EXIT_CHECK_FAILED
    ctx.say("check.passed", exercise=spec.id)
    try:
        event = build_event(
            install_id=ticket.install_id,
            run_seq=ticket.run_seq,
            exercise_id=spec.id,
            started_at=started_at,
            kit_version=__version__,
            used_hint=used_hint,
        )
    except ValueError:
        event = None
    if event is None or validate_event(event_to_json(event)):
        ctx.warn("check.invalid-event")
        return EXIT_ENVIRONMENT
    record = ResultRecord(
        event_id=event["eventId"],
        run_seq=ticket.run_seq,
        link_gen_at_start=ticket.link_gen_at_start,
        owner=ticket.owner_at_start,
        origin=ticket.origin_at_start,
        exercise_id=event["exerciseId"],
        occurred_at=event["occurredAt"],
        local_date=event["localDate"],
        kit_version=event["kitVersion"],
        used_hint=event["usedHint"],
        delivery="pending",
        reason=None,
    )
    if append_result(ctx.store, ticket, record):
        ctx.say("check.saved")
    else:
        ctx.say("check.repeat-today", exercise=spec.id)
    _send_after_check(ctx, offline)
    _warn_stale_now(ctx)
    return EXIT_OK


# --- other commands ---


def _cmd_start(ctx: _Context, args: argparse.Namespace) -> int:
    spec = _find_spec(ctx, args.exercise)
    from_scaffold = bool(args.scaffold)
    if from_scaffold and not spec.has_scaffold:
        ctx.warn("usage.no-scaffold", exercise=spec.id)
        return EXIT_USAGE
    try:
        copied, skipped = start_exercise(spec, ctx.kit_root, from_scaffold)
    except ValueError:
        ctx.warn("usage.no-scaffold", exercise=spec.id)
        return EXIT_USAGE
    except FileNotFoundError:
        ctx.warn("env.index-invalid", file=INDEX_PATH.as_posix())
        return EXIT_ENVIRONMENT
    work = work_dir_of(spec, ctx.kit_root).relative_to(ctx.kit_root).as_posix()
    ctx.say("start.copied", path=work, count=len(copied))
    if skipped:
        ctx.say("start.skipped", count=len(skipped))
    ctx.say("start.next", exercise=spec.id)
    return EXIT_OK


def _result_json(record: ResultRecord) -> JsonValue:
    return {
        "exerciseId": record.exercise_id,
        "occurredAt": record.occurred_at,
        "delivery": record.delivery,
        "reason": record.reason,
        "owner": record.owner,
    }


def _redacted(value: JsonValue) -> JsonValue:
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, list):
        return [_redacted(item) for item in value]
    if isinstance(value, dict):
        return {redact(name): _redacted(item) for name, item in value.items()}
    return value


def _origin_mismatch(state: State, origin: str | None) -> bool:
    return (
        state.linked_owner is not None
        and origin is not None
        and not link_origin_matches(state.linked_origin, origin)
    )


# Results of the linked account (and unowned ones, which the next link claims).
def _visible_results(state: State) -> list[ResultRecord]:
    owner = state.linked_owner
    origin_of_link = state.linked_origin if owner is not None else None
    return [
        record
        for record in state.results
        if record.owner is None
        or (record.owner == owner and record.origin == origin_of_link)
    ]


# What the tutor commands may send to the model provider: no login, GitHub id, times
# or delivery status. Consent and data come from one state snapshot, so a relink in
# between cannot show one account's history under another account's consent.
def _tutor_view(ctx: _Context, state: State) -> int:
    if consent_of(state) is None:
        ctx.warn("tutor.view-no-consent")
        return EXIT_CONSENT
    owner = state.linked_owner
    origin_of_link = state.linked_origin if owner is not None else None
    passed = dict.fromkeys(record.exercise_id for record in _visible_results(state))
    payload: dict[str, JsonValue] = {
        "locale": ctx.locale,
        "passed": list[JsonValue](passed),
        "hintsUsed": dict[str, JsonValue](hints_of(state, owner, origin_of_link)),
    }
    _emit(json.dumps(_redacted(payload), ensure_ascii=False, indent=2))
    return EXIT_OK


def _cmd_status(ctx: _Context, args: argparse.Namespace) -> int:
    state = ctx.store.read()
    if args.tutor:
        return _tutor_view(ctx, state)
    now = current_time()
    _warn_key_ignore(ctx)
    origin = _api_origin(ctx)
    api_configured = origin is not None
    origin_mismatch = _origin_mismatch(state, origin)
    owner = state.linked_owner
    origin_of_link = state.linked_origin if owner is not None else None
    # Another learner may have used this device before: their GitHub id and history
    # are never shown, only counted.
    visible = _visible_results(state)
    pending = sum(1 for record in visible if record.delivery == "pending")
    foreign = _foreign_count(state, owner)
    other_origin = other_origin_pending(state)
    passed = list(dict.fromkeys(record.exercise_id for record in visible))
    if args.json:
        payload: dict[str, JsonValue] = {
            "linked": owner is not None,
            "login": state.linked_login,
            "githubId": owner,
            "apiConfigured": api_configured,
            "relinkRequired": origin_mismatch,
            "locale": ctx.locale,
            "pending": pending,
            "foreignPending": foreign,
            "otherOriginPending": other_origin,
            "stalePending": _stale_count(state, now),
            "passed": list[JsonValue](passed),
            "hintsUsed": dict[str, JsonValue](hints_of(state, owner, origin_of_link)),
            "results": [_result_json(record) for record in visible],
        }
        _emit(json.dumps(_redacted(payload), ensure_ascii=False, indent=2))
    else:
        if owner is not None:
            ctx.say("status.linked", login=state.linked_login or "", github_id=owner)
        else:
            ctx.say("status.not-linked")
        ctx.say(
            "status.api-configured" if api_configured else "status.api-not-configured"
        )
        if origin_mismatch:
            ctx.say("status.origin-mismatch")
        ctx.say("status.passed", count=len(passed))
        ctx.say("status.pending", count=pending)
        for record in visible:
            ctx.say(
                "status.result",
                date=record.local_date,
                exercise=record.exercise_id,
                delivery=t(f"delivery.{record.delivery}", ctx.locale),
            )
        if foreign:
            ctx.say("queue.foreign", count=foreign)
        if other_origin:
            ctx.say("queue.other-origin", count=other_origin)
    _warn_stale(ctx, state, now)
    return EXIT_OK


_WHERE_LABELS: dict[str, str] = {
    "id": "where.id",
    "module": "where.module",
    "kind": "where.kind",
    "boss": "where.boss",
    "locale": "where.locale",
    "courseDir": "where.course-dir",
    "workDir": "where.work-dir",
    "readme": "where.readme",
    "hints": "where.hints",
}


def _cmd_where(ctx: _Context, args: argparse.Namespace) -> int:
    spec = _find_spec(ctx, args.exercise)
    course_dir = spec.dir.relative_to(ctx.kit_root).as_posix()
    readme_locale = ctx.locale if ctx.locale in spec.readmes else SOURCE_LOCALE
    hints = spec.hints.get(ctx.locale) or spec.hints.get(SOURCE_LOCALE) or []
    payload: dict[str, JsonValue] = {
        "id": spec.id,
        "module": spec.module,
        "kind": spec.kind,
        "boss": spec.boss,
        "locale": ctx.locale,
        "courseDir": course_dir,
        "workDir": work_dir_of(spec, ctx.kit_root).relative_to(ctx.kit_root).as_posix(),
        "readme": f"{course_dir}/README.{readme_locale}.md",
        "hints": len(hints),
    }
    if args.json:
        _emit(json.dumps(payload, ensure_ascii=False, indent=2))
        return EXIT_OK
    for name, value in payload.items():
        shown = value
        if isinstance(value, bool):
            shown = t("where.yes" if value else "where.no", ctx.locale)
        _emit(f"{t(_WHERE_LABELS[name], ctx.locale)}: {shown}")
    return EXIT_OK


def _cmd_hint(ctx: _Context, args: argparse.Namespace) -> int:
    spec = _find_spec(ctx, args.exercise)
    if args.mark_only:
        if not mark_hint_used(ctx.store, spec.id):
            ctx.warn("hint.no-consent")
            return EXIT_CONSENT
        ctx.say("hint.marked", exercise=spec.id)
        return EXIT_OK
    hint = next_hint(ctx.store, spec.id, spec.hints, ctx.locale)
    if hint is None:
        ctx.say("hint.none", exercise=spec.id)
        return EXIT_OK
    text, number, total = hint
    ctx.say("hint.text", number=number, total=total, text=text)
    return EXIT_OK


# None means the terminal cannot hide input: getpass would fall back to an echoing
# prompt (GetPassWarning), so the key is not asked for at all.
def _read_key_input(ctx: _Context) -> str | None:
    if not sys.stdin.isatty():
        return sys.stdin.readline()
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            return getpass.getpass(t("link.prompt", ctx.locale) + " ")
        except getpass.GetPassWarning:
            return None


def _cmd_link(ctx: _Context, _args: argparse.Namespace) -> int:
    typed = _read_key_input(ctx)
    if typed is None:
        ctx.warn("link.no-hidden-input")
        return EXIT_ENVIRONMENT
    key = typed.strip()
    if KEY_PATTERN.fullmatch(key) is None:
        ctx.warn("usage.bad-key-format")
        return EXIT_USAGE
    origin = _api_origin(ctx)
    if origin is None:
        ctx.warn("link.not-configured")
        return EXIT_UNAVAILABLE
    api = KitApi(origin)
    match api.whoami(key):
        case WhoamiOk(login=login, github_id=github_id):
            swap = KeySwap(ctx.home, key)
            try:
                # Released before _after_link, whose own send takes the same lock.
                with _send_lock(ctx):
                    record_link(
                        ctx.store,
                        github_id,
                        login,
                        key_fingerprint(key),
                        swap.persist,
                        restore_key=swap.restore,
                        origin=api.origin,
                    )
            except StateNotSynced:
                # The new state and key are in place; only the folder sync failed.
                ctx.warn("link.not-synced", login=login, home=str(ctx.home))
            except Exception:
                if not swap.written:
                    raise
                ctx.warn(_link_failure_message(swap), home=str(ctx.home))
                _debug_traceback(ctx)
                return EXIT_ENVIRONMENT
            else:
                ctx.say("link.done", login=login)
            _after_link(ctx, origin)
            return EXIT_OK
        case InvalidKey():
            ctx.warn("link.rejected")
            return EXIT_RELINK
        case Unavailable():
            ctx.warn("link.unavailable")
            return EXIT_UNAVAILABLE
        case ProtocolFailure():
            ctx.warn("env.whoami-invalid")
            return EXIT_ENVIRONMENT


# The link is saved, so neither a missing ignore rule nor a send problem changes the
# exit code: the queue stays as it was and `send` can be run later.
def _after_link(ctx: _Context, origin: str) -> None:
    _warn_key_ignore(ctx)
    try:
        _send(ctx, origin)
    except Exception:
        ctx.warn("link.send-failed")
        _debug_traceback(ctx)


# Never for a tutor command: a traceback names local paths, and its output may reach
# the model provider.
def _debug_traceback(ctx: _Context) -> None:
    if ctx.env.get(DEBUG_VARIABLE) == "1" and not ctx.tutor:
        _emit(traceback.format_exc(), error=True)


def _link_failure_message(swap: KeySwap) -> str:
    if swap.restore_failed:
        return "link.key-restore-failed"
    if not swap.restorable:
        return "link.not-saved-key-removed"
    return "link.not-saved"


# A running send keeps using the key it read, so link and unlink wait for it to end:
# no batch goes out with a key the learner already replaced or removed.
def _send_lock(ctx: _Context) -> AbstractContextManager[None]:
    return ctx.store.send_lock(lambda: ctx.warn("send.waiting"))


def _cmd_unlink(ctx: _Context, args: argparse.Namespace) -> int:
    with _send_lock(ctx):
        return _unlink_locked(ctx, args)


def _unlink_locked(ctx: _Context, _args: argparse.Namespace) -> int:
    state = ctx.store.read()
    # os.path.lexists: a dangling link in place of the key is still a file to delete.
    if state.linked_owner is None and not os.path.lexists(key_path(ctx.home)):
        dropped = drop_device_consent(ctx.store)
        ctx.say("unlink.not-linked")
        if dropped:
            ctx.say("unlink.consent-dropped")
        return EXIT_OK

    def drop_key() -> None:
        remove_key(ctx.home)

    outcome = clear_link(ctx.store, drop_key)
    if outcome.key_left:
        ctx.warn("unlink.key-not-removed", path=str(key_path(ctx.home)))
    else:
        ctx.say("unlink.done")
    if outcome.consent_dropped:
        ctx.say("unlink.consent-dropped")
    if not outcome.synced:
        ctx.warn("unlink.not-synced", home=str(ctx.home))
    return EXIT_ENVIRONMENT if outcome.key_left else EXIT_OK


def _cmd_repair_state(ctx: _Context, _args: argparse.Namespace) -> int:
    try:
        backup = repair_state(ctx.home, datetime.now(UTC))
    except StoreError:
        ctx.warn("state.nothing-to-repair")
        return EXIT_USAGE
    ctx.say("state.repaired", backup=str(backup))
    return EXIT_OK


def _cmd_send(ctx: _Context, args: argparse.Namespace) -> int:
    _warn_key_ignore(ctx)
    # One read gives both the link check and what --skip-refused may drop, so a relink
    # or a moved mark between two reads cannot slip through.
    state = ctx.store.read()
    # A damaged key file still counts as present: send_pending reports key-mismatch.
    if state.linked_owner is None or not key_path(ctx.home).exists():
        ctx.warn("link.required")
        return EXIT_RELINK
    skip = refused_skip_target(state) if args.skip_refused else None
    return _send(ctx, _api_origin(ctx), skip=skip)


def _cmd_lang(ctx: _Context, args: argparse.Namespace) -> int:
    locale = as_locale(args.locale) or ctx.locale
    with ctx.store.update() as state:
        state.locale = locale
    # t() takes the locale positionally, so this message's {locale} is filled here.
    _emit(MESSAGES["lang.saved"][locale].format_map({"locale": locale}))
    return EXIT_OK


# An opaque marker the tutor notes before a pause and compares after it: it changes
# with every link and unlink and never names the account, so a relink or an account
# switch during the pause stops the tutor without telling it who is linked.
def _link_marker(state: State) -> str:
    return str(state.link_generation) if state.linked_owner is not None else "none"


def _cmd_tutor_consent(ctx: _Context, args: argparse.Namespace) -> int:
    if args.accept:
        accept_consent(ctx.store, current_time())
        ctx.say("tutor.consent-accepted")
        return EXIT_OK
    if args.revoke:
        with ctx.store.update() as state:
            revoked = revoke_consent(state)
        ctx.say("tutor.consent-revoked" if revoked else "tutor.consent-none")
        return EXIT_OK
    state = ctx.store.read()
    if consent_of(state) is not None:
        ctx.say("tutor.consent-given")
        _emit(f"link: {_link_marker(state)}")
        return EXIT_OK
    ctx.say("tutor.privacy")
    return EXIT_CONSENT


# The names tempfile.mkstemp gives the key's temporary file: 8 characters from its
# fixed alphabet between the prefix and the suffix.
_KEY_TEMP_NAME = re.compile(
    re.escape(KEY_TEMP_PREFIX) + r"[a-z0-9_]{8}" + re.escape(TEMP_SUFFIX)
)


# Only the exact names the kit writes count, and only as regular files: a learner's
# own state.json.bak-notes, .state.notes.tmp or a folder of that name must never be
# offered for deletion.
def _is_kit_file(entry: os.DirEntry[str]) -> bool:
    if not entry.is_file(follow_symlinks=False):
        return False
    name = entry.name
    if name in (STATE_FILE, LOCK_FILE, SEND_LOCK_FILE, KEY_FILE_NAME):
        return True
    return (
        is_backup_name(name)
        or is_state_temp_name(name)
        or _KEY_TEMP_NAME.fullmatch(name) is not None
    )


# The folder may be shared with other programs (a custom PYCOURSE_HOME), so the
# learner sees exactly which files are the kit's own and can delete only those.
def _print_settings_folder(home: Path, locale: Locale) -> None:
    _emit(f"info {t('doctor.settings-dir', locale, path=str(home))}")
    try:
        with os.scandir(home) as entries:
            names = sorted(entry.name for entry in entries if _is_kit_file(entry))
    except FileNotFoundError:
        names = []
    if names:
        files = ", ".join(names)
        _emit(f"info {t('doctor.settings-files', locale, files=files)}")
    else:
        _emit(f"info {t('doctor.settings-none', locale)}")


def _can_import(name: str) -> bool:
    try:
        importlib.import_module(name)
    except ImportError:
        return False
    return True


def _git_runs() -> bool:
    git = shutil.which("git")
    if git is None:
        return False
    try:
        result = subprocess.run(
            [git, "--version"],
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=GIT_PROBE_TIMEOUT_S,
            check=False,
        )
    except OSError, subprocess.TimeoutExpired:
        return False
    return result.returncode == 0


def _cmd_doctor(ctx: _Context, _args: argparse.Namespace) -> int:
    return _run_doctor(ctx.kit_root, ctx.locale, home=ctx.home)


# Without a usable settings folder (home_problem) doctor still runs every other check
# and reports the folder as a failed one.
def _run_doctor(
    kit_root: Path,
    locale: Locale,
    *,
    home: Path | None = None,
    home_problem: str | None = None,
) -> int:
    try:
        specs: list[ExerciseSpec] | None = load_index(kit_root, __version__)
    except CourseIndexError:
        specs = None
    checks = (
        (sys.version_info[:2] == PYTHON_VERSION, "doctor.python"),
        (specs is not None, "doctor.index"),
        (specs is not None and all(s.dir.is_dir() for s in specs), "doctor.exercises"),
        (_can_import("pytest") and _can_import("mcp"), "doctor.imports"),
    )
    for passed, key in checks:
        _emit(f"{'ok' if passed else 'fail'} {t(key, locale)}")
    # A missing git is only a warning: the kit still works, the guard cannot run.
    if _git_runs():
        _emit(f"ok {t('doctor.git', locale)}")
    else:
        _emit(f"warn {t('doctor.git-missing', locale)}")
    if home_problem is not None:
        _emit(f"fail {home_problem}")
        return EXIT_ENVIRONMENT
    writable = True
    if home is not None:
        _print_settings_folder(home, locale)
        writable = _home_writable(home)
        if not writable:
            path = str(home)
            _emit(f"fail {t('doctor.settings-not-writable', locale, path=path)}")
    passed_all = all(passed for passed, _ in checks)
    return EXIT_OK if passed_all and writable else EXIT_ENVIRONMENT


# Every command writes there (the state lock at least), so a folder the kit can open
# but not write to, or a missing one whose nearest existing parent does not let the
# kit create it, fails here instead of in the first command that writes.
def _home_writable(home: Path) -> bool:
    current = home
    while not os.path.lexists(current):
        if current.parent == current:
            return False
        current = current.parent
    return os.access(current, os.W_OK | os.X_OK)


_COMMANDS: dict[str, Callable[[_Context, argparse.Namespace], int]] = {
    "check": _cmd_check,
    "start": _cmd_start,
    "status": _cmd_status,
    "where": _cmd_where,
    "hint": _cmd_hint,
    "link": _cmd_link,
    "unlink": _cmd_unlink,
    "repair-state": _cmd_repair_state,
    "send": _cmd_send,
    "lang": _cmd_lang,
    "tutor-consent": _cmd_tutor_consent,
    "doctor": _cmd_doctor,
}
