from __future__ import annotations

from typing import Optional

__all__ = [
    "TaskError",
    "ValidationError",
    "NotFoundError",
    "ConflictError",
    "AuthenticationError",
    "NotAuthenticatedError",
    "RateLimitError",
    "StorageError",
    # older names, kept so existing imports keep working
    "TaskNotFoundError",
    "TaskStorageError",
]


class TaskError(Exception):
    """Base class. ``field`` names the input the message is about, so a form can highlight it."""

    default_message = "Something went wrong."

    def __init__(
        self, message: Optional[str] = None, *, field: Optional[str] = None
    ) -> None:
        super().__init__(message or self.default_message)
        self.field = field

    @property
    def message(self) -> str:
        return str(self)


class ValidationError(TaskError):
    """The input is unacceptable (422)."""

    default_message = "That input isn't valid."


class NotFoundError(TaskError):
    """No such row for this user (404). Also used for rows that belong to somebody else."""

    default_message = "Not found."


class ConflictError(TaskError):
    """The request clashes with existing data, e.g. a taken username (409)."""

    default_message = "That conflicts with existing data."


class AuthenticationError(TaskError):
    """Credentials or session are not acceptable (401)."""

    default_message = "Authentication failed."


class NotAuthenticatedError(AuthenticationError):
    """No valid session. The handler also clears the dead cookie from the browser."""

    default_message = "Please sign in."


class RateLimitError(TaskError):
    """Too many attempts (429). ``retry_after`` is whole seconds, sent as the Retry-After header."""

    default_message = "Too many requests. Try again later."

    def __init__(
        self,
        message: Optional[str] = None,
        *,
        retry_after: int = 60,
        field: Optional[str] = None,
    ) -> None:
        super().__init__(message, field=field)
        try:
            self.retry_after = max(1, int(retry_after))
        except (TypeError, ValueError):
            self.retry_after = 60


class StorageError(TaskError):
    """The database is unavailable or failed (503). The cause is logged, never shown."""

    default_message = "The database is unavailable right now. Please try again shortly."


# Older names for the same classes.
TaskNotFoundError = NotFoundError
TaskStorageError = StorageError
