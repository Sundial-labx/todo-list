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
    """The Postgres connection string from the environment, or None.

    Looks at DATABASE_URL, then POSTGRES_URL (what the Vercel + Supabase integration creates, the
    pooled one), then any prefixed variant such as TODO_POSTGRES_URL (a custom prefix chosen in the
    integration). The NON_POOLING variant is deliberately ignored: serverless needs the pooler.
    """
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
    """Make a Supabase / Vercel URL acceptable to libpq.

    * Vercel's integration appends ``supa=base-pooler.x``, which libpq rejects as an unknown
      URI option, so it is removed.
    * SSL is required for any non-local host (Supabase refuses plain connections).
    """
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


class Conn:
    """A thin wrapper giving SQLite and Postgres connections the same small interface.

    Both run in autocommit mode; transactions are explicit via begin / commit / rollback.
    Rows support ``row["column"]`` access on both backends.
    """

    def __init__(self, raw: Any, kind: str) -> None:
        self.raw = raw
        self.kind = kind

    def _sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.kind == "postgres" else sql

    def execute(self, sql: str, params: Optional[Sequence[Any]] = None) -> Any:
        if params is None:
            return self.raw.execute(self._sql(sql))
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

    def rollback(self) -> None:
        try:
            self.raw.execute("ROLLBACK")
        except DB_ERRORS:
            pass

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
    raw = sqlite3.connect(path, timeout=10, isolation_level=None)
    raw.row_factory = sqlite3.Row
    try:
        raw.execute("PRAGMA journal_mode=WAL")
    except sqlite3.Error:  # e.g. network drives; the default journal still works
        pass
    return Conn(raw, "sqlite")
