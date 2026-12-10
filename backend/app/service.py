"""Task persistence, scoped to the signed-in user.

Every public operation takes the authenticated user's id (an int from ``users.id``) as its first
argument, and every query filters on it, so one user can never read or change another's rows.
The tables are created by the migrations in ``database.py``; nothing here creates schema.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Iterable, Mapping, Optional, Union

from .database import Database
from .errors import (
    NotFoundError,
    StorageError,
    TaskError,
    TaskNotFoundError,
    TaskStorageError,
    ValidationError,
)
from .util import iso, parse_dt, squash

from .db import DB_ERRORS, Conn, connect_postgres, connect_sqlite, postgres_url

logger = logging.getLogger("premium_todo.service")

__all__ = [
    "MAX_ASSIGNEE",
    "MAX_ID",
    "MAX_TEXT",
    "NotFound",
    "STATUS_LABELS",
    "Task",
    "TaskError",
    "TaskNotFoundError",
    "TaskService",
    "TaskStorageError",
    "ValidationError",
]

#: short alias used by routes.py
NotFound = NotFoundError

MAX_TEXT = 200
MAX_ID = 2**63 - 1
MAX_ASSIGNEE = 40
MAX_TASKS_PER_USER = 5000
MAX_LIST_LIMIT = 1000
STATUS_LABELS = {
    "todo": "To do",
    "in_progress": "In Progress",
    "in_review": "In Review",
    "done": "Done",
}
STATUS_ORDER = tuple(STATUS_LABELS)
SORT_KEYS = ("newest", "due", "name", "status")
_UNSET: Any = object()
_STATUS_LOOKUP = {
    **{key: key for key in STATUS_LABELS},
    **{value.lower(): key for key, value in STATUS_LABELS.items()},
    **{value.lower().replace(" ", "_"): key for key, value in STATUS_LABELS.items()},
}
_ORDER_SQL = {
    "newest": "created DESC, id DESC",
    "due": "due IS NULL, due ASC, id DESC",
    "name": "id ASC",  # re-sorted case-insensitively in Python
    "status": (
        "CASE status "
        + " ".join(
            f"WHEN '{status}' THEN {index}" for index, status in enumerate(STATUS_ORDER)
        )
        + " END ASC, id DESC"
    ),
}


# ---------------------------------------------------------------------------
# Task object
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Task:
    id: int
    user_id: int
    text: str
    status: str
    assignee: str
    due: Optional[date]
    created: datetime
    completed_at: Optional[datetime]
    prev_status: str
    list_id: Optional[int] = None

    @property
    def done(self) -> bool:
        return self.status == "done"

    @property
    def status_label(self) -> str:
        return STATUS_LABELS[self.status]

    def to_view_dict(self) -> dict:
        return {
            "id": self.id,
            "text": self.text,
            "done": self.done,
            "status": self.status,
            "assignee": self.assignee,
            "due": self.due,
            "created": self.created,
            "completed_at": self.completed_at,
            "prev_status": self.prev_status,
            "list_id": self.list_id,
        }

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "text": self.text,
            "status": self.status,
            "status_label": self.status_label,
            "done": self.done,
            "assignee": self.assignee,
            "due": self.due.isoformat() if self.due else None,
            "created": self.created.isoformat(timespec="seconds"),
            "completed_at": (
                self.completed_at.isoformat(timespec="seconds")
                if self.completed_at
                else None
            ),
            "prev_status": self.prev_status,
            "list_id": self.list_id,
        }


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def validate_user_id(raw: Any) -> int:
    """The authenticated user's id. Must come from the session, never from client input."""
    if isinstance(raw, bool) or not isinstance(raw, int) or not 1 <= raw <= MAX_ID:
        raise ValidationError("Invalid authenticated user.")
    return raw


def validate_id(raw: Any, what: str = "Task") -> int:
    if isinstance(raw, bool) or not isinstance(raw, int) or not 1 <= raw <= MAX_ID:
        raise ValidationError(f"{what} id must be a positive integer.")
    return raw


def validate_text(raw: Any) -> str:
    if not isinstance(raw, str):
        raise ValidationError("Task text must be a string.", field="text")
    value = squash(raw)
    if not value:
        raise ValidationError("Task text cannot be empty.", field="text")
    if len(value) > MAX_TEXT:
        raise ValidationError(f"Task text exceeds {MAX_TEXT} characters.", field="text")
    return value


def validate_assignee(raw: Any) -> str:
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raise ValidationError("Assignee must be a string.", field="assignee")
    value = squash(raw)
    if len(value) > MAX_ASSIGNEE:
        raise ValidationError(
            f"Assignee exceeds {MAX_ASSIGNEE} characters.", field="assignee"
        )
    return value


def validate_status(raw: Any) -> str:
    if isinstance(raw, str):
        key = " ".join(raw.strip().lower().split())
        result = _STATUS_LOOKUP.get(key) or _STATUS_LOOKUP.get(key.replace(" ", "_"))
        if result:
            return result
    raise ValidationError(
        f"Unknown status. Use one of: {', '.join(STATUS_ORDER)}.", field="status"
    )


def validate_due(raw: Any) -> Optional[date]:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    if isinstance(raw, str):
        try:
            return date.fromisoformat(raw.strip()[:10])
        except ValueError:
            pass
    raise ValidationError("Due date must be an ISO date (YYYY-MM-DD).", field="due")


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------
class TaskService:
    def __init__(self, db: Database) -> None:
        self._db = db

    def now(self) -> datetime:
        return self._db.now()

    # -- helpers ----------------------------------------------------------------
    @staticmethod
    def _to_task(row: Any) -> Task:
        due_raw = row["due"]
        try:
            due = validate_due(due_raw) if due_raw else None
        except ValidationError:
            due = None  # a bad value in an old row must not take a request down
        list_id = row["list_id"]
        return Task(
            id=int(row["id"]),
            user_id=int(row["user_id"]),
            text=row["text"],
            status=row["status"],
            assignee=row["assignee"],
            due=due,
            created=parse_dt(row["created"]) or datetime.min,
            completed_at=parse_dt(row["completed_at"]),
            prev_status=row["prev_status"],
            list_id=int(list_id) if list_id is not None else None,
        )

    @staticmethod
    def _fetch(conn: Any, user_id: int, task_id: int) -> Task:
        row = conn.execute(
            "SELECT * FROM tasks WHERE user_id = ? AND id = ?", (user_id, task_id)
        ).fetchone()
        if row is None:
            # Same answer for "does not exist" and "belongs to someone else".
            raise NotFoundError("Task not found.")
        return TaskService._to_task(row)

    @staticmethod
    def _check_list(conn: Any, user_id: int, list_id: int) -> None:
        row = conn.execute(
            "SELECT id FROM lists WHERE id = ? AND user_id = ?", (list_id, user_id)
        ).fetchone()
        if row is None:
            raise NotFoundError("List not found.")

    def _status_columns(self, current: Task, status: str) -> dict:
        if status == "done":
            return {
                "status": "done",
                "prev_status": current.status,
                "completed_at": iso(self.now()),
            }
        return {"status": status, "completed_at": None}

    # -- create / read -----------------------------------------------------------
    def create_task(
        self,
        user_id: int,
        text: str,
        *,
        assignee: Optional[str] = "",
        due: Any = None,
        status: str = "todo",
        list_id: Optional[int] = None,
    ) -> Task:
        owner = validate_user_id(user_id)
        text_value = validate_text(text)
        assignee_value = validate_assignee(assignee)
        due_value = validate_due(due)
        status_value = validate_status(status)
        list_value = validate_id(list_id, "List") if list_id is not None else None
        now = self.now()
        with self._db.write() as conn:
            if list_value is not None:
                self._check_list(conn, owner, list_value)
            count = conn.execute(
                "SELECT COUNT(*) AS n FROM tasks WHERE user_id = ?", (owner,)
            ).fetchone()["n"]
            if count >= MAX_TASKS_PER_USER:
                raise ValidationError("Task limit reached for this account.")
            row = conn.execute(
                "INSERT INTO tasks (user_id, list_id, text, status, assignee, due, "
                "created, completed_at, prev_status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'todo') RETURNING id",
                (
                    owner,
                    list_value,
                    text_value,
                    status_value,
                    assignee_value,
                    due_value.isoformat() if due_value else None,
                    iso(now),
                    iso(now) if status_value == "done" else None,
                ),
            ).fetchone()
            return self._fetch(conn, owner, int(row["id"]))

    def get_task(self, user_id: int, task_id: int) -> Task:
        owner, tid = validate_user_id(user_id), validate_id(task_id)
        with self._db.read() as conn:
            return self._fetch(conn, owner, tid)

    def list_tasks(
        self,
        user_id: int,
        *,
        status: Optional[Union[str, Iterable[str]]] = None,
        done: Optional[bool] = None,
        query: str = "",
        assignee: Optional[str] = None,
        overdue: bool = False,
        due_from: Any = None,
        due_to: Any = None,
        list_id: Optional[int] = None,
        sort: str = "newest",
        limit: Optional[int] = None,
        today: Optional[date] = None,
    ) -> "list[Task]":
        owner = validate_user_id(user_id)
        sort_key = sort.strip().lower() if isinstance(sort, str) else ""
        if sort_key not in _ORDER_SQL:
            raise ValidationError(
                f"Unknown sort. Use one of: {', '.join(SORT_KEYS)}.", field="sort"
            )
        if limit is not None:
            if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
                raise ValidationError("limit must be a positive integer.")
            limit = min(limit, MAX_LIST_LIMIT)
        if not isinstance(query, str):
            raise ValidationError("query must be a string.")

        clauses = ["user_id = ?"]
        params: "list[Any]" = [owner]
        if list_id is not None:
            clauses.append("list_id = ?")
            params.append(validate_id(list_id, "List"))
        if status is not None:
            raw = [status] if isinstance(status, str) else list(status)
            statuses = sorted({validate_status(value) for value in raw})
            if statuses:
                clauses.append(f"status IN ({', '.join('?' for _ in statuses)})")
                params.extend(statuses)
        if done is not None:
            if not isinstance(done, bool):
                raise ValidationError("done must be a boolean.")
            clauses.append("status = ?" if done else "status != ?")
            params.append("done")
        if overdue:
            clauses.append("status != 'done' AND due IS NOT NULL AND due < ?")
            params.append((today or self.now().date()).isoformat())
        start, end = validate_due(due_from), validate_due(due_to)
        if start:
            clauses.append("due IS NOT NULL AND due >= ?")
            params.append(start.isoformat())
        if end:
            clauses.append("due IS NOT NULL AND due <= ?")
            params.append(end.isoformat())

        sql = (
            f"SELECT * FROM tasks WHERE {' AND '.join(clauses)} "
            f"ORDER BY {_ORDER_SQL[sort_key]}"
        )
        with self._db.read() as conn:
            tasks = [self._to_task(r) for r in conn.execute(sql, params).fetchall()]

        if sort_key == "name":
            tasks.sort(key=lambda t: (t.text.casefold(), t.id))
        needle = squash(query).casefold()
        if needle:
            tasks = [
                t
                for t in tasks
                if needle in t.text.casefold() or needle in t.assignee.casefold()
            ]
        if assignee is not None:
            target = validate_assignee(assignee).casefold()
            tasks = [t for t in tasks if t.assignee.casefold() == target]
        return tasks[:limit] if limit else tasks

    def count(self, user_id: int) -> int:
        owner = validate_user_id(user_id)
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM tasks WHERE user_id = ?", (owner,)
            ).fetchone()
            return int(row["n"])

    # -- update ------------------------------------------------------------------
    def update_task(
        self,
        user_id: int,
        task_id: int,
        *,
        text: Any = _UNSET,
        assignee: Any = _UNSET,
        due: Any = _UNSET,
        status: Any = _UNSET,
        list_id: Any = _UNSET,
    ) -> Task:
        owner, tid = validate_user_id(user_id), validate_id(task_id)
        changes: dict = {}
        if text is not _UNSET:
            changes["text"] = validate_text(text)
        if assignee is not _UNSET:
            changes["assignee"] = validate_assignee(assignee)
        if due is not _UNSET:
            parsed = validate_due(due)
            changes["due"] = parsed.isoformat() if parsed else None
        new_list: Optional[int] = None
        if list_id is not _UNSET:
            new_list = validate_id(list_id, "List") if list_id is not None else None
            changes["list_id"] = new_list
        new_status = validate_status(status) if status is not _UNSET else None
        if not changes and new_status is None:
            raise ValidationError("No task fields were supplied for update.")
        with self._db.write() as conn:
            current = self._fetch(conn, owner, tid)
            if new_list is not None:
                self._check_list(conn, owner, new_list)
            if new_status is not None and new_status != current.status:
                changes.update(self._status_columns(current, new_status))
            if changes:
                assignments = ", ".join(f"{column} = ?" for column in changes)
                conn.execute(
                    f"UPDATE tasks SET {assignments} WHERE user_id = ? AND id = ?",
                    [*changes.values(), owner, tid],
                )
            return self._fetch(conn, owner, tid)

    def set_status(self, user_id: int, task_id: int, status: str) -> Task:
        return self.update_task(user_id, task_id, status=status)

    def toggle_done(
        self, user_id: int, task_id: int, done: Optional[bool] = None
    ) -> Task:
        owner, tid = validate_user_id(user_id), validate_id(task_id)
        if done is not None and not isinstance(done, bool):
            raise ValidationError("done must be a boolean or None.")
        with self._db.write() as conn:
            current = self._fetch(conn, owner, tid)
            target = (not current.done) if done is None else done
            if target == current.done:
                return current
            status = (
                "done"
                if target
                else (current.prev_status if current.prev_status != "done" else "todo")
            )
            changes = self._status_columns(current, status)
            assignments = ", ".join(f"{column} = ?" for column in changes)
            conn.execute(
                f"UPDATE tasks SET {assignments} WHERE user_id = ? AND id = ?",
                [*changes.values(), owner, tid],
            )
            return self._fetch(conn, owner, tid)

    # -- delete ------------------------------------------------------------------
    def delete_task(self, user_id: int, task_id: int) -> Task:
        owner, tid = validate_user_id(user_id), validate_id(task_id)
        with self._db.write() as conn:
            task = self._fetch(conn, owner, tid)
            conn.execute("DELETE FROM tasks WHERE user_id = ? AND id = ?", (owner, tid))
            return task

    def clear_completed(self, user_id: int) -> int:
        owner = validate_user_id(user_id)
        with self._db.write() as conn:
            cur = conn.execute(
                "DELETE FROM tasks WHERE user_id = ? AND status = 'done'", (owner,)
            )
            return max(0, int(getattr(cur, "rowcount", 0) or 0))

    def clear_all(self, user_id: int) -> int:
        owner = validate_user_id(user_id)
        with self._db.write() as conn:
            cur = conn.execute("DELETE FROM tasks WHERE user_id = ?", (owner,))
            return max(0, int(getattr(cur, "rowcount", 0) or 0))

    # -- stats -------------------------------------------------------------------
    def get_stats(
        self, user_id: int, now: Optional[datetime] = None
    ) -> "dict[str, int]":
        owner = validate_user_id(user_id)
        tasks = self.list_tasks(owner)
        current = now or self.now()
        today = current.date()
        week_ago, week_ahead = current - timedelta(days=7), today + timedelta(days=7)
        by_status = {status: 0 for status in STATUS_ORDER}
        for task in tasks:
            by_status[task.status] += 1
        total = len(tasks)
        completed = by_status["done"]
        return {
            "total": total,
            "completed": completed,
            "remaining": total - completed,
            "todo": by_status["todo"],
            "in_progress": by_status["in_progress"],
            "in_review": by_status["in_review"],
            "pct": int(completed / total * 100) if total else 0,
            "overdue": sum(1 for t in tasks if not t.done and t.due and t.due < today),
            "due_today": sum(1 for t in tasks if not t.done and t.due == today),
            "added_week": sum(1 for t in tasks if t.created >= week_ago),
            "completed_week": sum(
                1 for t in tasks if t.completed_at and t.completed_at >= week_ago
            ),
            "progress_due_soon": sum(
                1
                for t in tasks
                if t.status == "in_progress" and t.due and today <= t.due <= week_ahead
            ),
            "review_overdue": sum(
                1 for t in tasks if t.status == "in_review" and t.due and t.due < today
            ),
        }

    # -- import ------------------------------------------------------------------
    def import_tasks(
        self, user_id: int, items: Iterable[Mapping[str, Any]]
    ) -> "tuple[int, int]":
        """Import legacy task dictionaries into the signed-in user's account (no list)."""
        owner = validate_user_id(user_id)
        rows: "list[tuple]" = []
        skipped = 0
        for item in items:
            if not isinstance(item, Mapping) or not isinstance(item.get("text"), str):
                skipped += 1
                continue
            text_value = squash(item["text"], MAX_TEXT)
            if not text_value:
                skipped += 1
                continue
            raw_status = item.get("status")
            status = raw_status if raw_status in STATUS_LABELS else "todo"
            if item.get("done") is True:
                status = "done"
            elif status == "done":
                status = "todo"
            assignee = item.get("assignee")
            assignee_value = (
                squash(assignee, MAX_ASSIGNEE) if isinstance(assignee, str) else ""
            )
            try:
                due_value = validate_due(item.get("due"))
            except ValidationError:
                due_value = None
            created = parse_dt(item.get("created")) or self.now()
            completed = parse_dt(item.get("completed_at")) or (
                created if status == "done" else None
            )
            previous = item.get("prev_status")
            if previous not in STATUS_LABELS or previous == "done":
                previous = "todo"
            rows.append(
                (
                    owner,
                    text_value,
                    status,
                    assignee_value,
                    due_value.isoformat() if due_value else None,
                    iso(created),
                    iso(completed) if status == "done" and completed else None,
                    previous,
                )
            )
        if not rows:
            return 0, skipped
        with self._db.write() as conn:
            current = int(
                conn.execute(
                    "SELECT COUNT(*) AS n FROM tasks WHERE user_id = ?", (owner,)
                ).fetchone()["n"]
            )
            room = max(0, MAX_TASKS_PER_USER - current)
            skipped += max(0, len(rows) - room)
            rows = rows[:room]
            if rows:
                conn.executemany(
                    "INSERT INTO tasks (user_id, text, status, assignee, due, created, "
                    "completed_at, prev_status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    rows,
                )
        return len(rows), skipped
