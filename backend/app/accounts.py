"""Accounts: registration, login, sessions, password changes and account deletion.

Everything database-related about users lives here. Pure helpers (hashing, tokens, lockout maths,
input rules) are in ``security.py``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Optional, Tuple

from . import security
from .database import Database
from .errors import (
    AuthenticationError,
    ConflictError,
    NotAuthenticatedError,
    RateLimitError,
    ValidationError,
)
from .util import iso, parse_dt

logger = logging.getLogger("premium_todo.accounts")

__all__ = ["AccountService", "User"]

_BAD_LOGIN = "Incorrect username or password."


@dataclass(frozen=True)
class User:
    id: int
    username: str
    created: str

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "username": self.username, "created": self.created}


def _user_from_row(row: Any) -> User:
    return User(id=int(row["id"]), username=row["username"], created=row["created"])


class AccountService:
    def __init__(self, db: Database) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------
    def register(self, username: Any, password: Any) -> User:
        name = security.validate_username(username)
        security.validate_password(password, name)
        password_hash = security.hash_password(
            password
        )  # slow: done outside the transaction
        now = iso(self._db.now())
        try:
            with self._db.write() as conn:
                row = conn.execute(
                    "INSERT INTO users (username, password_hash, created) "
                    "VALUES (?, ?, ?) RETURNING id",
                    (name, password_hash, now),
                ).fetchone()
        except ConflictError:
            raise ConflictError(
                "That username is already taken.", field="username"
            ) from None
        return User(id=int(row["id"]), username=name, created=now)

    # ------------------------------------------------------------------
    # Login / logout
    # ------------------------------------------------------------------
    def login(self, username: Any, password: Any) -> Tuple[User, str]:
        """Check the credentials and open a session. Returns ``(user, cookie_token)``."""
        if not isinstance(username, str) or not isinstance(password, str):
            raise AuthenticationError(_BAD_LOGIN)
        name = security.normalize_username(username)

        with self._db.read() as conn:
            row = conn.execute(
                "SELECT id, username, password_hash, created, locked_until "
                "FROM users WHERE username = ?",
                (name,),
            ).fetchone()

        if row is None:
            security.burn_password_time(password)
            raise AuthenticationError(_BAD_LOGIN)

        now = self._db.now()
        wait = security.remaining_lock(parse_dt(row["locked_until"]), now)
        if wait:
            raise RateLimitError(
                "Too many failed attempts. Try again later.", retry_after=wait
            )

        if not security.verify_password(row["password_hash"], password):
            locked_for = self._record_failure(int(row["id"]))
            if locked_for:
                raise RateLimitError(
                    "Too many failed attempts. Try again later.",
                    retry_after=locked_for,
                )
            raise AuthenticationError(_BAD_LOGIN)

        user = _user_from_row(row)
        new_hash = (
            security.hash_password(password)
            if security.needs_rehash(row["password_hash"])
            else None
        )
        token, token_hash = security.new_session_token()
        stamp = iso(self._db.now())
        with self._db.write() as conn:
            if new_hash:
                conn.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?",
                    (new_hash, user.id),
                )
            conn.execute(
                "UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = ?",
                (user.id,),
            )
            conn.execute(
                "INSERT INTO sessions (token_hash, user_id, created, last_seen) "
                "VALUES (?, ?, ?, ?)",
                (token_hash, user.id, stamp, stamp),
            )
            self._trim_sessions(conn, user.id)
        return user, token

    def logout(self, token: Any) -> None:
        """Close one session. Unknown or malformed tokens are ignored."""
        if not security.looks_like_token(token):
            return
        with self._db.write() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE token_hash = ?",
                (security.hash_token(token),),
            )

    def logout_everywhere(self, user_id: int) -> None:
        with self._db.write() as conn:
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    # ------------------------------------------------------------------
    # Session lookup (called on every protected request)
    # ------------------------------------------------------------------
    def get_user_for_token(self, token: Any) -> User:
        """Return the user for a cookie token or raise ``NotAuthenticatedError``."""
        if not security.looks_like_token(token):
            raise NotAuthenticatedError()
        token_hash = security.hash_token(token)
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT u.id, u.username, u.created, "
                "s.created AS s_created, s.last_seen AS s_last_seen "
                "FROM sessions s JOIN users u ON u.id = s.user_id "
                "WHERE s.token_hash = ?",
                (token_hash,),
            ).fetchone()
        if row is None:
            raise NotAuthenticatedError()

        now = self._db.now()
        created = parse_dt(row["s_created"])
        last_seen = parse_dt(row["s_last_seen"])
        if (
            created is None
            or last_seen is None
            or security.session_expired(created, last_seen, now)
        ):
            self.logout(token)
            raise NotAuthenticatedError()

        if security.should_touch(last_seen, now):
            with self._db.write() as conn:
                conn.execute(
                    "UPDATE sessions SET last_seen = ? WHERE token_hash = ?",
                    (iso(now), token_hash),
                )
        return _user_from_row(row)

    # ------------------------------------------------------------------
    # Password change / account deletion
    # ------------------------------------------------------------------
    def change_password(
        self,
        user_id: int,
        current_password: Any,
        new_password: Any,
        keep_token: Optional[str] = None,
    ) -> None:
        """Change the password and drop every session except ``keep_token``'s."""
        username = self._check_password(user_id, current_password, "current_password")
        security.validate_password(new_password, username)
        if new_password == current_password:
            raise ValidationError(
                "The new password must be different from the current one.",
                field="new_password",
            )
        new_hash = security.hash_password(new_password)
        keep_hash = (
            security.hash_token(keep_token)
            if security.looks_like_token(keep_token)
            else None
        )
        with self._db.write() as conn:
            conn.execute(
                "UPDATE users SET password_hash = ?, failed_logins = 0, "
                "locked_until = NULL WHERE id = ?",
                (new_hash, user_id),
            )
            if keep_hash:
                conn.execute(
                    "DELETE FROM sessions WHERE user_id = ? AND token_hash <> ?",
                    (user_id, keep_hash),
                )
            else:
                conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    def delete_account(self, user_id: int, password: Any) -> None:
        """Delete the user and all their data. Needs the current password."""
        self._check_password(user_id, password, "password")
        with self._db.write() as conn:
            # Deleted explicitly: SQLite does not enforce ON DELETE CASCADE unless
            # PRAGMA foreign_keys is on, and this keeps both backends identical.
            conn.execute("DELETE FROM tasks WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM lists WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))

    # ------------------------------------------------------------------
    # Housekeeping
    # ------------------------------------------------------------------
    def purge_expired_sessions(self) -> int:
        """Delete sessions that are idle too long or past the absolute maximum age."""
        now = self._db.now()
        idle_cutoff = iso(now - security.SESSION_TTL)
        age_cutoff = iso(now - security.SESSION_MAX_AGE)
        with self._db.write() as conn:
            cur = conn.execute(
                "DELETE FROM sessions WHERE last_seen < ? OR created < ?",
                (idle_cutoff, age_cutoff),
            )
            return max(0, int(getattr(cur, "rowcount", 0) or 0))

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _check_password(self, user_id: int, password: Any, field: str) -> str:
        """Verify ``password`` for ``user_id``; return the username. Counts failures toward lockout."""
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT username, password_hash, locked_until FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        if row is None:
            raise NotAuthenticatedError()
        wait = security.remaining_lock(parse_dt(row["locked_until"]), self._db.now())
        if wait:
            raise RateLimitError(
                "Too many failed attempts. Try again later.", retry_after=wait
            )
        if not isinstance(password, str) or not security.verify_password(
            row["password_hash"], password
        ):
            locked_for = self._record_failure(user_id)
            if locked_for:
                raise RateLimitError(
                    "Too many failed attempts. Try again later.",
                    retry_after=locked_for,
                )
            raise AuthenticationError("Incorrect password.", field=field)
        return row["username"]

    def _record_failure(self, user_id: int) -> int:
        """Count one wrong password. Returns lockout seconds if this attempt triggered one, else 0."""
        now = self._db.now()
        with self._db.write() as conn:
            suffix = " FOR UPDATE" if conn.kind == "postgres" else ""
            row = conn.execute(
                "SELECT failed_logins FROM users WHERE id = ?" + suffix, (user_id,)
            ).fetchone()
            if row is None:
                return 0
            failed, locked_until = security.after_failed_login(
                int(row["failed_logins"]), now
            )
            conn.execute(
                "UPDATE users SET failed_logins = ?, locked_until = ? WHERE id = ?",
                (failed, iso(locked_until) if locked_until else None, user_id),
            )
        return security.remaining_lock(locked_until, now)

    @staticmethod
    def _trim_sessions(conn: Any, user_id: int) -> None:
        """Keep only the newest MAX_SESSIONS_PER_USER sessions for this user."""
        conn.execute(
            "DELETE FROM sessions WHERE user_id = ? AND token_hash NOT IN ("
            "SELECT token_hash FROM sessions WHERE user_id = ? "
            "ORDER BY last_seen DESC, created DESC LIMIT ?)",
            (user_id, user_id, security.MAX_SESSIONS_PER_USER),
        )
