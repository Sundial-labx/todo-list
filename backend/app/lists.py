from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List

from .database import MAX_LIST_NAME, Database
from .errors import NotFoundError, ValidationError
from .util import iso, parse_dt, squash

logger = logging.getLogger("premium_todo.lists")

MAX_LISTS_PER_USER = 200


@dataclass(frozen=True)
class TaskList:
    id: int
    name: str
    created: datetime
    open_count: int
    total_count: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "created": iso(self.created),
            "open_count": self.open_count,
            "total_count": self.total_count,
        }


def validate_list_name(raw: Any) -> str:
    if not isinstance(raw, str):
        raise ValidationError("List name must be text.", field="name")
    name = squash(raw)
    if not name:
        raise ValidationError("Enter a name for the list.", field="name")
    if len(name) > MAX_LIST_NAME:
        raise ValidationError(
            f"List names can be at most {MAX_LIST_NAME} characters (this one has {len(name)}).",
            field="name",
        )
    return name


def _validate_list_id(raw: Any) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 1:
        raise ValidationError("List id must be a positive integer.")
    return raw


# One query gives each list with how many items are open (not done) and how many there are in all.
_SELECT = (
    "SELECT l.id, l.name, l.created, "
    "COUNT(t.id) AS total_count, "
    "COALESCE(SUM(CASE WHEN t.status != 'done' THEN 1 ELSE 0 END), 0) AS open_count "
    "FROM lists l LEFT JOIN tasks t ON t.list_id = l.id AND t.user_id = l.user_id "
    "WHERE l.user_id = ? "
)
_GROUP = "GROUP BY l.id, l.name, l.created "


def _to_list(row: Any) -> TaskList:
    return TaskList(
        id=int(row["id"]),
        name=row["name"],
        created=parse_dt(row["created"]) or datetime.now().replace(microsecond=0),
        open_count=int(row["open_count"]),
        total_count=int(row["total_count"]),
    )


class ListService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # -- helpers --------------------------------------------------------------
    @staticmethod
    def _get(conn: Any, user_id: int, list_id: int) -> TaskList:
        row = conn.execute(
            _SELECT + "AND l.id = ? " + _GROUP, (user_id, list_id)
        ).fetchone()
        if row is None:
            raise NotFoundError("That list doesn't exist.")
        return _to_list(row)

    # -- create ---------------------------------------------------------------
    def create(self, user_id: int, name: Any) -> TaskList:
        clean = validate_list_name(name)
        with self.db.write() as conn:
            count = conn.execute(
                "SELECT COUNT(*) AS n FROM lists WHERE user_id = ?", (user_id,)
            ).fetchone()["n"]
            if count >= MAX_LISTS_PER_USER:
                raise ValidationError(
                    f"You can have up to {MAX_LISTS_PER_USER} lists. Delete one first.",
                    field="name",
                )
            new_id = int(
                conn.execute(
                    "INSERT INTO lists (user_id, name, created) VALUES (?, ?, ?) RETURNING id",
                    (user_id, clean, iso(self.db.now())),
                ).fetchall()[0]["id"]
            )
            result = self._get(conn, user_id, new_id)
        logger.info("user %s created list %s", user_id, new_id)
        return result

    # -- read -----------------------------------------------------------------
    def get(self, user_id: int, list_id: int) -> TaskList:
        list_id = _validate_list_id(list_id)
        with self.db.read() as conn:
            return self._get(conn, user_id, list_id)

    def list_for(self, user_id: int) -> List[TaskList]:
        with self.db.read() as conn:
            rows = conn.execute(
                _SELECT + _GROUP + "ORDER BY l.created ASC, l.id ASC", (user_id,)
            )
            return [_to_list(r) for r in rows]

    # -- update ---------------------------------------------------------------
    def rename(self, user_id: int, list_id: int, name: Any) -> TaskList:
        list_id = _validate_list_id(list_id)
        clean = validate_list_name(name)
        with self.db.write() as conn:
            changed = conn.execute(
                "UPDATE lists SET name = ? WHERE id = ? AND user_id = ?",
                (clean, list_id, user_id),
            ).rowcount
            if not changed:
                raise NotFoundError("That list doesn't exist.")
            result = self._get(conn, user_id, list_id)
        logger.info("user %s renamed list %s", user_id, list_id)
        return result

    # -- delete ---------------------------------------------------------------
    def delete(self, user_id: int, list_id: int) -> TaskList:
        """Delete the list and every item in it (one transaction); returns the list as it was."""
        list_id = _validate_list_id(list_id)
        with self.db.write() as conn:
            before = self._get(conn, user_id, list_id)
            conn.execute(
                "DELETE FROM tasks WHERE list_id = ? AND user_id = ?",
                (list_id, user_id),
            )
            conn.execute(
                "DELETE FROM lists WHERE id = ? AND user_id = ?", (list_id, user_id)
            )
        logger.info(
            "user %s deleted list %s (%s items)", user_id, list_id, before.total_count
        )
        return before
