from __future__ import annotations

import unicodedata
from datetime import date, datetime, timezone
from typing import Any, Optional

__all__ = ["iso", "parse_dt", "squash", "utcnow"]


def utcnow() -> datetime:
    """The current time as a naive UTC datetime without microseconds."""
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _naive_utc(value: datetime) -> datetime:
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.replace(microsecond=0)


def iso(value: datetime) -> str:
    """A datetime as ISO text, to the second. Aware values are converted to UTC first."""
    if not isinstance(value, datetime):
        raise TypeError(f"iso() needs a datetime, got {type(value).__name__}")
    return _naive_utc(value).isoformat(timespec="seconds")


def parse_dt(value: Any) -> Optional[datetime]:
    """Read a datetime from ISO text (also ``...Z`` and ``+01:00`` forms), a datetime or a date.

    Returns a naive UTC datetime, or None for None, empty, or unreadable input. Never raises, so a
    bad value in an old row or an import file cannot take a request down.
    """
    if value is None:
        return None
    if isinstance(value, datetime):  # before ``date``: datetime is a subclass of it
        return _naive_utc(value)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or len(text) > 40:
        return None
    if text[-1] in "Zz":
        text = text[:-1] + "+00:00"
    try:
        return _naive_utc(datetime.fromisoformat(text))
    except ValueError:
        return None


# Characters that are invisible or reorder text and have no place in a task name or username:
# zero-width space / word joiner / BOM, and the bidirectional overrides used for spoofing.
# (ZWJ and ZWNJ are kept: emoji sequences and several scripts need them.)
_INVISIBLE = frozenset(
    "\u200b\u2060\ufeff\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
)


def squash(text: Any, limit: Optional[int] = None) -> str:
    """Clean user text: NFC-normalise, drop control and invisible characters, trim, and collapse
    every run of whitespace to one space. ``limit`` cuts the result to that many characters.

    Non-strings give ``""``. It does NOT cap length unless asked: validators compare the length with
    their maximum and report it, rather than silently truncating.
    """
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFC", text)
    kept = []
    for ch in text:
        if ch in _INVISIBLE:
            continue
        if unicodedata.category(ch) == "Cc" and not ch.isspace():
            continue  # NUL, bell, escape, ... (real whitespace is handled by split below)
        kept.append(ch)
    cleaned = " ".join("".join(kept).split())
    if limit is not None and len(cleaned) > limit:
        cleaned = cleaned[: max(limit, 0)].rstrip()
    return cleaned
