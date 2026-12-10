from __future__ import annotations

import logging
import threading
from typing import Callable, Dict, Optional, TypeVar

from .accounts import AccountService
from .database import Database
from .errors import TaskError
from .lists import ListService
from .service import TaskService

logger = logging.getLogger("premium_todo.registry")

__all__ = ["accounts", "get_database", "lists", "reset", "set_database", "tasks"]

T = TypeVar("T")

_lock = threading.RLock()
_database: Optional[Database] = None
_services: Dict[str, object] = {}


def get_database() -> Database:
    """The shared database, opened (and its tables created / upgraded) on first use."""
    global _database
    db = _database
    if db is not None:
        return db
    with _lock:
        if _database is None:
            candidate = Database.from_env()
            try:
                candidate.initialize()
            except BaseException:
                candidate.close()
                raise
            _database = candidate
            _purge_old_sessions(candidate)
        return _database


def _purge_old_sessions(db: Database) -> None:
    """Housekeeping on every cold start: drop expired sessions. Never blocks start-up."""
    try:
        removed = AccountService(db).purge_expired_sessions()
        if removed:
            logger.info("purged %s expired sessions", removed)
    except TaskError:
        logger.warning("could not purge expired sessions", exc_info=True)


def _service(name: str, factory: Callable[[Database], T]) -> T:
    svc = _services.get(name)
    if svc is None:
        with _lock:
            svc = _services.get(name)
            if svc is None:
                svc = factory(get_database())
                _services[name] = svc
    return svc  # type: ignore[return-value]


def tasks() -> TaskService:
    return _service("tasks", TaskService)


def lists() -> ListService:
    return _service("lists", ListService)


def accounts() -> AccountService:
    return _service("accounts", AccountService)


# ---------------------------------------------------------------------------
# For tests and shutdown
# ---------------------------------------------------------------------------
def set_database(db: Database) -> None:
    """Use this database from now on (tests pass an in-memory one). Services are rebuilt on it."""
    global _database
    with _lock:
        _close_current()
        _database = db
        _services.clear()


def reset() -> None:
    """Close the database and forget every service; the next call starts afresh."""
    global _database
    with _lock:
        _close_current()
        _database = None
        _services.clear()


def _close_current() -> None:
    if _database is not None:
        try:
            _database.close()
        except Exception:  # noqa: BLE001 - closing must never raise during teardown
            logger.warning("error while closing the database", exc_info=True)
