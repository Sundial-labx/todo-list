from __future__ import annotations

import logging
import os
import queue
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterator, List, Optional, Tuple, Union

from .db import (
    DB_ERRORS,
    Conn,
    auth_schema_statements,
    connect_postgres,
    connect_sqlite,
    is_unique_violation,
    postgres_url,
)
from .errors import ConflictError, StorageError
from .util import iso, utcnow

logger = logging.getLogger("premium_todo.database")

__all__ = ["MAX_LIST_NAME", "SCHEMA_VERSION", "Database"]

MAX_LIST_NAME = 60
DEFAULT_SQLITE_PATH = Path(__file__).resolve().parent.parent / "data" / "todo.db"

#: a pooled connection idle longer than this is tested before reuse (servers drop idle ones)
STALE_AFTER = 20.0
_CONNECT_ATTEMPTS = 3
_MIGRATION_LOCK = 727_001  # arbitrary constant for pg_advisory_xact_lock


def _env_int(name: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


# ---------------------------------------------------------------------------
# Connection pool
# ---------------------------------------------------------------------------
class _Lease:
    """One connection checked out of the pool by one thread."""

    __slots__ = ("conn", "healthy", "in_tx")

    def __init__(self, conn: Conn) -> None:
        self.conn = conn
        self.healthy = (
            True  # set False when the connection may be broken: it is then closed
        )
        self.in_tx = False


class _Pool:
    """A small bounded pool. A connection is used by one thread at a time."""

    def __init__(self, factory: Callable[[], Conn], size: int, timeout: float) -> None:
        self._factory = factory
        self._size = size
        self._timeout = timeout
        self._idle: "queue.LifoQueue[Tuple[Conn, float]]" = queue.LifoQueue()
        self._lock = threading.Lock()
        self._open = 0
        self._closed = False

    def _connect(self) -> Conn:
        for attempt in range(1, _CONNECT_ATTEMPTS + 1):
            try:
                return self._factory()
            except DB_ERRORS as exc:
                if attempt == _CONNECT_ATTEMPTS:
                    logger.error("could not connect to the database", exc_info=exc)
                    raise StorageError() from exc
                time.sleep(0.2 * attempt)
        raise StorageError()  # pragma: no cover (loop always returns or raises)

    @staticmethod
    def _usable(conn: Conn, last_used: float) -> bool:
        if getattr(conn.raw, "closed", False):  # psycopg
            return False
        if time.monotonic() - last_used > STALE_AFTER:
            return conn.ping()
        return True

    def _discard(self, conn: Conn) -> None:
        conn.close()
        with self._lock:
            self._open -= 1

    def acquire(self) -> _Lease:
        deadline = time.monotonic() + self._timeout
        while True:
            try:
                conn, last_used = self._idle.get_nowait()
            except queue.Empty:
                conn = None  # type: ignore[assignment]
                last_used = 0.0
            if conn is not None:
                if self._usable(conn, last_used):
                    return _Lease(conn)
                self._discard(conn)
                continue

            with self._lock:
                if self._closed:
                    raise StorageError()
                can_open = self._open < self._size
                if can_open:
                    self._open += 1
            if can_open:
                try:
                    return _Lease(self._connect())
                except BaseException:
                    with self._lock:
                        self._open -= 1
                    raise

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                logger.error("database pool exhausted (size %s)", self._size)
                raise StorageError("The server is busy. Please try again.")
            try:
                conn, last_used = self._idle.get(timeout=remaining)
            except queue.Empty:
                logger.error("database pool exhausted (size %s)", self._size)
                raise StorageError("The server is busy. Please try again.") from None
            if self._usable(conn, last_used):
                return _Lease(conn)
            self._discard(conn)

    def release(self, lease: _Lease) -> None:
        if lease.healthy and not self._closed:
            self._idle.put((lease.conn, time.monotonic()))
        else:
            self._discard(lease.conn)

    def close(self) -> None:
        with self._lock:
            self._closed = True
        while True:
            try:
                conn, _ = self._idle.get_nowait()
            except queue.Empty:
                break
            self._discard(conn)


# ---------------------------------------------------------------------------
# Schema migrations. Append new ones at the END with the next number; never edit an applied one.
# Each runs inside the migration transaction. Every step is idempotent, so a database created by an
# earlier version of the app (tables already there) upgrades cleanly.
# ---------------------------------------------------------------------------
def _types(kind: str) -> Tuple[str, str]:
    """(primary-key column type, integer-reference type)."""
    if kind == "postgres":
        return "BIGSERIAL PRIMARY KEY", "BIGINT"
    return "INTEGER PRIMARY KEY AUTOINCREMENT", "INTEGER"


def _columns(conn: Conn, table: str) -> List[str]:
    """Column names of ``table`` (a constant of ours, never user input)."""
    if conn.kind == "postgres":
        rows = conn.execute(
            "SELECT column_name AS name FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = ?",
            (table,),
        ).fetchall()
    else:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return [r["name"] for r in rows]


def _m1_accounts(conn: Conn) -> None:
    for statement in auth_schema_statements(conn.kind):
        conn.execute(statement)


def _m2_tasks_and_lists(conn: Conn) -> None:
    pk, big = _types(conn.kind)
    conn.execute(f"""CREATE TABLE IF NOT EXISTS lists (
            id      {pk},
            user_id {big} NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            name    TEXT NOT NULL,
            created TEXT NOT NULL
        )""")
    conn.execute(f"""CREATE TABLE IF NOT EXISTS tasks (
            id           {pk},
            user_id      {big} NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            list_id      {big} REFERENCES lists(id) ON DELETE CASCADE,
            text         TEXT NOT NULL,
            status       TEXT NOT NULL DEFAULT 'todo'
                         CHECK (status IN ('todo', 'in_progress', 'in_review', 'done')),
            assignee     TEXT NOT NULL DEFAULT '',
            due          TEXT,
            created      TEXT NOT NULL,
            completed_at TEXT,
            prev_status  TEXT NOT NULL DEFAULT 'todo'
        )""")


def _m3_legacy_task_columns(conn: Conn) -> None:
    """Databases made by older versions may lack newer task columns; add what is missing."""
    _, big = _types(conn.kind)
    wanted = {
        "list_id": big,
        "assignee": "TEXT NOT NULL DEFAULT ''",
        "due": "TEXT",
        "completed_at": "TEXT",
        "prev_status": "TEXT NOT NULL DEFAULT 'todo'",
    }
    have = set(_columns(conn, "tasks"))
    for column, definition in wanted.items():
        if column not in have:
            conn.execute(f"ALTER TABLE tasks ADD COLUMN {column} {definition}")


def _m4_indexes_and_rls(conn: Conn) -> None:
    for statement in (
        "CREATE INDEX IF NOT EXISTS idx_tasks_user_status ON tasks(user_id, status)",
        "CREATE INDEX IF NOT EXISTS idx_tasks_user_list ON tasks(user_id, list_id)",
        "CREATE INDEX IF NOT EXISTS idx_tasks_user_created ON tasks(user_id, created)",
        "CREATE INDEX IF NOT EXISTS idx_lists_user ON lists(user_id)",
    ):
        conn.execute(statement)
    if conn.kind == "postgres":  # no policies: Supabase's public API can read nothing
        for table in ("tasks", "lists", "users", "sessions"):
            conn.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


_MIGRATIONS: List[Tuple[int, Callable[[Conn], None]]] = [
    (1, _m1_accounts),
    (2, _m2_tasks_and_lists),
    (3, _m3_legacy_task_columns),
    (4, _m4_indexes_and_rls),
]
SCHEMA_VERSION = _MIGRATIONS[-1][0]


def _schema_version(conn: Conn) -> int:
    try:
        row = conn.execute(
            "SELECT COALESCE(MAX(version), 0) AS v FROM schema_migrations"
        ).fetchone()
        return int(row["v"])
    except DB_ERRORS:  # the table does not exist yet
        return 0


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
class Database:
    def __init__(
        self,
        *,
        url: Optional[str] = None,
        path: Optional[Union[str, Path]] = None,
        pool_size: Optional[int] = None,
        clock: Optional[Callable[[], datetime]] = None,
    ) -> None:
        """Give ``url`` for Postgres or ``path`` for SQLite (``":memory:"`` works, for tests).
        ``clock`` replaces the time source, so tests can control "now"."""
        if url and path:
            raise ValueError("pass either url or path, not both")
        self._clock = clock or utcnow
        self._local = threading.local()
        timeout = float(_env_int("DB_POOL_TIMEOUT", 10))

        if url:
            self.backend = "postgres"
            size = pool_size or _env_int("DB_POOL_SIZE", 5)
            factory: Callable[[], Conn] = lambda: connect_postgres(url)  # noqa: E731
        else:
            target = str(path) if path is not None else str(DEFAULT_SQLITE_PATH)
            self.backend = "sqlite"
            memory = target == ":memory:"
            if not memory:
                try:
                    Path(target).expanduser().parent.mkdir(parents=True, exist_ok=True)
                except OSError as exc:
                    logger.error("cannot create the database folder", exc_info=exc)
                    raise StorageError() from exc
            # every in-memory connection is its own empty database, so there must be exactly one
            size = 1 if memory else (pool_size or _env_int("DB_POOL_SIZE", 4))
            factory = lambda: connect_sqlite(Path(target))  # noqa: E731
        self._pool = _Pool(factory, size, timeout)

    @classmethod
    def from_env(cls) -> "Database":
        url = postgres_url()
        if url:
            return cls(url=url)
        if os.environ.get("VERCEL"):
            logger.error(
                "no Postgres URL is configured (DATABASE_URL / POSTGRES_URL); "
                "Vercel's disk is ephemeral, so SQLite is not used there"
            )
            raise StorageError()
        return cls(path=os.environ.get("TODO_DB_PATH") or DEFAULT_SQLITE_PATH)

    # -- time -----------------------------------------------------------------
    def now(self) -> datetime:
        """The current time (naive UTC)."""
        return self._clock()

    # -- sessions and transactions ---------------------------------------------
    @staticmethod
    def _translate(exc: BaseException) -> Exception:
        if is_unique_violation(exc):
            return ConflictError("That already exists.")
        logger.error("database error", exc_info=exc)
        return StorageError()

    @contextmanager
    def _session(self) -> Iterator[_Lease]:
        outer: Optional[_Lease] = getattr(self._local, "lease", None)
        if outer is not None:  # nested call on this thread: share the connection
            yield outer
            return
        lease = self._pool.acquire()
        self._local.lease = lease
        try:
            yield lease
        except DB_ERRORS as exc:
            lease.healthy = False
            raise self._translate(exc) from exc
        finally:
            self._local.lease = None
            self._pool.release(lease)

    @contextmanager
    def read(self) -> Iterator[Conn]:
        """A connection for SELECTs (autocommit: each statement sees the latest committed data)."""
        with self._session() as lease:
            yield lease.conn

    @contextmanager
    def write(self) -> Iterator[Conn]:
        """A connection inside one transaction: commit on success, roll back on any exception."""
        with self._session() as lease:
            if (
                lease.in_tx
            ):  # joined an outer transaction; the outer block commits or rolls back
                yield lease.conn
                return
            lease.conn.begin()
            lease.in_tx = True
            try:
                yield lease.conn
            except BaseException:
                lease.in_tx = False
                if not lease.conn.rollback():
                    lease.healthy = (
                        False  # could not roll back: do not reuse this connection
                    )
                raise
            lease.in_tx = False
            try:
                lease.conn.commit()
            except BaseException:
                lease.healthy = False
                lease.conn.rollback()
                raise

    # -- lifecycle --------------------------------------------------------------
    def initialize(self) -> None:
        """Create or upgrade the tables. Safe to call on every start and from many instances at once."""
        with self.read() as conn:
            if _schema_version(conn) >= SCHEMA_VERSION:
                return
        with self.write() as conn:
            if conn.kind == "postgres":
                # serialise concurrent cold starts; released automatically at commit
                conn.execute("SELECT pg_advisory_xact_lock(?)", (_MIGRATION_LOCK,))
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version INTEGER PRIMARY KEY, applied TEXT NOT NULL)"
            )
            done = _schema_version(conn)  # re-read now that we hold the lock
            for version, migrate in _MIGRATIONS:
                if version <= done:
                    continue
                migrate(conn)
                conn.execute(
                    "INSERT INTO schema_migrations (version, applied) VALUES (?, ?)",
                    (version, iso(self.now())),
                )
                logger.info("applied schema migration %s", version)

    def ping(self) -> bool:
        try:
            with self.read() as conn:
                return conn.ping()
        except StorageError:
            return False

    def close(self) -> None:
        self._pool.close()

    def __repr__(self) -> str:
        return f"<Database {self.backend}>"
