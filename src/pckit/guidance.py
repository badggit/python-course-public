from collections.abc import Mapping, Sequence
from datetime import datetime

from pckit.messages import Locale, as_locale
from pckit.store import (
    StateStore,
    add_hint,
    add_tutor_hint,
    consent_of,
    record_consent,
)

FALLBACK_HINT_LOCALE: Locale = "ru"
DEFAULT_LOCALE: Locale = "en"


# Order: --lang, PYCOURSE_LANG, the saved choice, the first two letters of LANG, then
# English. A value the course does not support is skipped, not treated as an error.
def resolve_locale(
    env: Mapping[str, str], stored: str | None, cli: str | None
) -> Locale:
    lang = env.get("LANG")
    candidates = (cli, env.get("PYCOURSE_LANG"), stored, lang[:2] if lang else None)
    for candidate in candidates:
        locale = as_locale(candidate)
        if locale is not None:
            return locale
    return DEFAULT_LOCALE


# Authored hints are always in ru; other languages may lag behind. Once every hint
# has been given the last one repeats, and each call still counts as a hint used.
def next_hint(
    store: StateStore,
    exercise_id: str,
    hints: Mapping[str, Sequence[str]],
    locale: Locale,
) -> tuple[str, int, int] | None:
    texts = hints.get(locale) or hints.get(FALLBACK_HINT_LOCALE) or ()
    if not texts:
        return None
    with store.update() as state:
        used = add_hint(state, exercise_id)
    index = min(used, len(texts) - 1)
    return texts[index], index + 1, len(texts)


# The tutor's own hint: the result counts as made with a hint, while `hint` still
# starts from the first authored hint. The tutor may run this after a pause, so the
# consent of the account linked right now is checked under the same lock as the
# write; without it nothing is recorded and False comes back.
def mark_hint_used(store: StateStore, exercise_id: str) -> bool:
    with store.update() as state:
        if consent_of(state) is None:
            return False
        add_tutor_hint(state, exercise_id)
        return True


# Only the consent of the linked account (or of the unlinked device) counts.
def has_consent(store: StateStore) -> bool:
    return consent_of(store.read()) is not None


def accept_consent(store: StateStore, now: datetime) -> None:
    aware = now if now.tzinfo is not None else now.astimezone()
    with store.update() as state:
        record_consent(state, aware.isoformat(timespec="milliseconds"))
