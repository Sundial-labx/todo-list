from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import unicodedata
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Tuple

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .errors import ValidationError

# ---------------------------------------------------------------------------
# Settings (environment variables, with safe defaults)
# ---------------------------------------------------------------------------


def _int_env(name: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


COOKIE_NAME = "todo_session"
#: a session lasts this long after its last use ...
SESSION_TTL = timedelta(days=_int_env("SESSION_TTL_DAYS", 14))
#: ... but never longer than this after it was created, however often it is used
SESSION_MAX_AGE = timedelta(days=_int_env("SESSION_MAX_DAYS", 60))
#: the stored "last seen" time is only rewritten this often (keeps reads cheap)
SESSION_TOUCH_INTERVAL = timedelta(hours=1)
#: most live sessions one account may hold; the oldest are dropped beyond this
MAX_SESSIONS_PER_USER = _int_env("MAX_SESSIONS_PER_USER", 20)

MAX_FAILED_LOGINS = _int_env("MAX_FAILED_LOGINS", 5)
LOCKOUT = timedelta(minutes=_int_env("LOCKOUT_MINUTES", 10))

USERNAME_MIN, USERNAME_MAX = 3, 64
PASSWORD_MIN, PASSWORD_MAX = 8, 128

# ---------------------------------------------------------------------------
# Password hashing: Argon2id (the OWASP first choice), salted and parameterised per hash.
# ---------------------------------------------------------------------------
_hasher = PasswordHasher()
_dummy_hash: Optional[str] = None


def configure_hasher(**params: int) -> None:
    """Swap the Argon2 cost parameters. Tests use a tiny cost; production keeps the defaults."""
    global _hasher, _dummy_hash
    _hasher = PasswordHasher(**params)
    _dummy_hash = None


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(stored_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(stored_hash: str) -> bool:
    try:
        return _hasher.check_needs_rehash(stored_hash)
    except InvalidHashError:
        return False


def burn_password_time(password: str) -> None:
    """Do the same work as a real check, so an unknown username is not faster than a wrong password."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = _hasher.hash("not-a-real-password")
    verify_password(_dummy_hash, password)


# ---------------------------------------------------------------------------
# Session tokens: 256 random bits in the cookie, only a SHA-256 of it in the database,
# so a leaked database cannot be replayed as live sessions.
# ---------------------------------------------------------------------------
_TOKEN_RE = re.compile(
    r"[A-Za-z0-9_-]{43}"
)  # token_urlsafe(32) is always 43 characters


def hash_token(token: str) -> str:
    """SHA-256 hex digest of a cookie token. Safe without a salt: the token is 256 random bits."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_session_token() -> Tuple[str, str]:
    """Return ``(token, token_hash)``: send the token to the browser, store only the hash."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def looks_like_token(raw: Any) -> bool:
    """Cheap shape check so garbage cookies never cost a database round trip."""
    return isinstance(raw, str) and _TOKEN_RE.fullmatch(raw) is not None


def tokens_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def session_expired(created: datetime, last_seen: datetime, now: datetime) -> bool:
    """Idle too long, or older than the absolute maximum age."""
    return now - last_seen > SESSION_TTL or now - created > SESSION_MAX_AGE


def should_touch(last_seen: datetime, now: datetime) -> bool:
    return now - last_seen >= SESSION_TOUCH_INTERVAL


def cookie_settings(secure: bool) -> Dict[str, Any]:
    """Keyword arguments for ``response.set_cookie``. ``secure`` should be True behind HTTPS."""
    return {
        "key": COOKIE_NAME,
        "httponly": True,
        "secure": secure,
        "samesite": "lax",
        "path": "/",
        "max_age": int(SESSION_TTL.total_seconds()),
    }


# ---------------------------------------------------------------------------
# Login lockout (pure: the caller stores the numbers)
# ---------------------------------------------------------------------------
def remaining_lock(locked_until: Optional[datetime], now: datetime) -> int:
    """Whole seconds left on a lockout, 0 if not locked."""
    if locked_until is None or locked_until <= now:
        return 0
    return max(1, int((locked_until - now).total_seconds()) + 1)


def after_failed_login(failed: int, now: datetime) -> Tuple[int, Optional[datetime]]:
    """New ``(failed_count, locked_until)`` after one more wrong password."""
    failed += 1
    if failed >= MAX_FAILED_LOGINS:
        return 0, now + LOCKOUT
    return failed, None


# ---------------------------------------------------------------------------
# Input rules
# ---------------------------------------------------------------------------
_USERNAME_RE = re.compile(r"[a-z0-9][a-z0-9._@+-]*")
_COMMON_PASSWORDS = frozenset(
    {
        "password",
        "password1",
        "password123",
        "12345678",
        "123456789",
        "1234567890",
        "qwertyuiop",
        "qwerty123",
        "iloveyou",
        "letmein123",
        "welcome123",
        "admin1234",
        "11111111",
        "00000000",
        "abc12345",
        "passw0rd",
        "changeme",
    }
)


def normalize_username(raw: str) -> str:
    """NFKC + trim + casefold, so 'Ａlice' and 'alice ' are the same account."""
    return unicodedata.normalize("NFKC", raw).strip().casefold()


def validate_username(raw: Any) -> str:
    if not isinstance(raw, str):
        raise ValidationError("Username must be text.", field="username")
    name = normalize_username(raw)
    if not USERNAME_MIN <= len(name) <= USERNAME_MAX:
        raise ValidationError(
            f"Username must be {USERNAME_MIN}-{USERNAME_MAX} characters.",
            field="username",
        )
    if not _USERNAME_RE.fullmatch(name):
        raise ValidationError(
            "Username may use letters, digits and . _ - @ + and must start with a letter or digit.",
            field="username",
        )
    return name


def validate_password(raw: Any, username: str = "") -> str:
    """Return the password unchanged if acceptable. Passwords are never trimmed or altered."""
    if not isinstance(raw, str):
        raise ValidationError("Password must be text.", field="password")
    if not PASSWORD_MIN <= len(raw) <= PASSWORD_MAX:
        raise ValidationError(
            f"Password must be {PASSWORD_MIN}-{PASSWORD_MAX} characters.",
            field="password",
        )
    if "\x00" in raw or not raw.strip():
        raise ValidationError(
            "Password contains characters that are not allowed.", field="password"
        )
    folded = raw.casefold()
    if folded in _COMMON_PASSWORDS:
        raise ValidationError(
            "That password is too common. Choose another.", field="password"
        )
    if username and folded == normalize_username(username):
        raise ValidationError(
            "Password cannot be the same as the username.", field="password"
        )
    return raw
