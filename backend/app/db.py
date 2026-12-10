from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

try:  # the driver is only needed when a Postgres URL is configured
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # pragma: no cover
    psycopg = None  # type: ignore[assignment]
    dict_row = None  # type: ignore[assignment]

#: every exception type a database call can raise
DB_ERRORS: Tuple[type, ...] = (sqlite3.Error,) + ((psycopg.Error,) if psycopg else ())

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", ""}


def postgres_url() -> Optional[str]:

    names: List[str] = ["DATABASE_URL", "POSTGRES_URL"]
    names += sorted(
        k for k in os.environ if k.endswith("_POSTGRES_URL") and k != "POSTGRES_URL"
    )
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return None


def clean_url(url: str) -> str:

    parts = urlsplit(url)
    query = [
        (k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != "supa"
    ]
    if (parts.hostname or "") not in _LOCAL_HOSTS and not any(
        k == "sslmode" for k, _ in query
    ):
        query.append(("sslmode", "require"))
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
    )


def is_unique_violation(exc: BaseException) -> bool:
    """True if ``exc`` is a UNIQUE / PRIMARY KEY violation on either backend.

    Useful where ``ON CONFLICT`` is not an option. SQLite reports it as ``IntegrityError`` with a
    "UNIQUE constraint failed" message; Postgres uses SQLSTATE 23505.
    """
    if isinstance(exc, sqlite3.IntegrityError):
        return "unique" in str(exc).lower() or "primary key" in str(exc).lower()
    return getattr(exc, "sqlstate", None) == "23505"


def auth_schema_statements(kind: str) -> List[str]:
    """DDL for the ``users`` and ``sessions`` tables, for ``kind`` in ``"sqlite"`` / ``"postgres"``.

    All statements are idempotent (IF NOT EXISTS), so running them at every start-up is safe.
    Pass the result to ``Conn.apply`` from ``Database``'s schema bootstrap. Timestamps are ISO text,
    like the existing tables.

    On Postgres, row-level security is switched on with no policies: Supabase's public API (anon /
    authenticated keys) can then read nothing, while this backend, which connects as the table
    owner, is unaffected. Tenant isolation inside the app is still the ``user_id = ?`` filters.
    """
    if kind not in {"sqlite", "postgres"}:
        raise ValueError(f"unknown database kind {kind!r}")
    pg = kind == "postgres"
    pk = "BIGSERIAL PRIMARY KEY" if pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
    big = "BIGINT" if pg else "INTEGER"
    statements = [
        f"""CREATE TABLE IF NOT EXISTS users (
            id            {pk},
            username      TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created       TEXT NOT NULL,
            failed_logins INTEGER NOT NULL DEFAULT 0,
            locked_until  TEXT
        )""",
        f"""CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            user_id    {big} NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created    TEXT NOT NULL,
            last_seen  TEXT NOT NULL
        )""",
        "CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_sessions_last_seen ON sessions(last_seen)",
    ]
    if pg:
        statements += [
            "ALTER TABLE users ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE sessions ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE IF EXISTS tasks ENABLE ROW LEVEL SECURITY",
            "ALTER TABLE IF EXISTS lists ENABLE ROW LEVEL SECURITY",
        ]
    return statements


class Conn:
    """A thin wrapper giving SQLite and Postgres connections the same small interface.

    Both run in autocommit mode; transactions are explicit via begin / commit / rollback.
    Rows support ``row["column"]`` access on both backends.


    """

    def __init__(self, raw: Any, kind: str) -> None:
        self.raw = raw
        self.kind = kind

    def _sql(self, sql: str, with_params: bool = True) -> str:
        if self.kind != "postgres":
            return sql
        if with_params:
            return sql.replace("%", "%%").replace("?", "%s")
        return sql  # psycopg does not interpret % when there are no parameters

    def execute(self, sql: str, params: Optional[Sequence[Any]] = None) -> Any:
        if params is None:
            return self.raw.execute(self._sql(sql, with_params=False))
        return self.raw.execute(self._sql(sql), params)

    def executemany(self, sql: str, rows: Iterable[Sequence[Any]]) -> None:
        if self.kind == "postgres":
            with self.raw.cursor() as cur:
                cur.executemany(self._sql(sql), list(rows))
        else:
            self.raw.executemany(sql, rows)

    def begin(self) -> None:
        self.raw.execute("BEGIN" if self.kind == "postgres" else "BEGIN IMMEDIATE")

    def commit(self) -> None:
        self.raw.execute("COMMIT")

    def rollback(self) -> bool:
        """Roll back; returns False if that failed (the connection must then not be reused)."""
        try:
            self.raw.execute("ROLLBACK")
            return True
        except DB_ERRORS:
            return False

    def apply(self, statements: Iterable[str]) -> None:
        """Run several statements (normally DDL) as one all-or-nothing transaction."""
        self.begin()
        try:
            for statement in statements:
                self.execute(statement)
        except BaseException:
            self.rollback()
            raise
        self.commit()

    def ping(self) -> bool:
        """True if the connection answers a trivial query (for health checks)."""
        try:
            self.execute("SELECT 1").fetchone()
            return True
        except DB_ERRORS:
            return False

    def close(self) -> None:
        try:
            self.raw.close()
        except DB_ERRORS:
            pass


def connect_postgres(url: str) -> Conn:
    if psycopg is None:
        raise RuntimeError(
            "Postgres is configured but psycopg is missing: pip install 'psycopg[binary]'"
        )
    raw = psycopg.connect(
        clean_url(url),
        autocommit=True,
        row_factory=dict_row,
        connect_timeout=10,
        prepare_threshold=None,  # required behind Supabase's transaction pooler (pgbouncer)
    )
    return Conn(raw, "postgres")


def connect_sqlite(path: Path) -> Conn:
    # check_same_thread=False: the pool hands a connection to one thread at a time, never two at once
    raw = sqlite3.connect(
        path, timeout=10, isolation_level=None, check_same_thread=False
    )
    raw.row_factory = sqlite3.Row
    try:
        raw.execute("PRAGMA journal_mode=WAL")
    except sqlite3.Error:  # e.g. network drives; the default journal still works
        pass
    return Conn(raw, "sqlite")
