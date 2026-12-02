from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Query, Response

from . import service as svc
from .export import tasks_to_csv
from .schemas import Removed, StatsOut, TaskCreate, TaskOut, TaskPatch, ToggleBody

router = APIRouter(prefix="/api")


def _now(tz: Optional[str]) -> Optional[datetime]:
    """'Now' in the visitor's timezone (naive), or None to use the server clock."""
    if not tz:
        return None
    try:
        return datetime.now(ZoneInfo(tz)).replace(tzinfo=None, microsecond=0)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        raise svc.ValidationError(f"Unknown timezone {tz!r}.")


def _out(task: svc.Task) -> TaskOut:
    return TaskOut(**task.to_dict(), prev_status=task.prev_status)


@router.get("/health")
def health() -> dict:
    service = svc.get_service()
    return {"status": "ok", "db": service.backend, "tasks": service.count()}


@router.get("/tasks", response_model=List[TaskOut])
def list_tasks(
    status: Optional[List[str]] = Query(None),
    done: Optional[bool] = None,
    q: str = "",
    assignee: Optional[str] = None,
    overdue: bool = False,
    due_from: Optional[date] = None,
    due_to: Optional[date] = None,
    sort: str = "newest",
    limit: Optional[int] = Query(None, ge=1),
    tz: Optional[str] = None,
) -> List[TaskOut]:
    now = _now(tz)
    tasks = svc.list_tasks(
        status=status,
        done=done,
        query=q,
        assignee=assignee,
        overdue=overdue,
        due_from=due_from,
        due_to=due_to,
        sort=sort,
        limit=limit,
        today=now.date() if now else None,
    )
    return [_out(t) for t in tasks]


@router.post("/tasks", response_model=TaskOut, status_code=201)
def create_task(body: TaskCreate) -> TaskOut:
    return _out(
        svc.create_task(
            body.text, assignee=body.assignee, due=body.due, status=body.status
        )
    )


@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: int) -> TaskOut:
    return _out(svc.get_task(task_id))


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(task_id: int, body: TaskPatch) -> TaskOut:
    fields = {name: getattr(body, name) for name in body.model_fields_set}
    return _out(svc.update_task(task_id, **fields))


@router.post("/tasks/{task_id}/toggle", response_model=TaskOut)
def toggle_task(task_id: int, body: Optional[ToggleBody] = None) -> TaskOut:
    return _out(svc.toggle_done(task_id, body.done if body else None))


@router.delete("/tasks/{task_id}", response_model=TaskOut)
def delete_task(task_id: int) -> TaskOut:
    return _out(svc.delete_task(task_id))


@router.delete("/tasks", response_model=Removed)
def clear_tasks(scope: str = Query(..., pattern="^(completed|all)$")) -> Removed:
    removed = svc.clear_completed() if scope == "completed" else svc.clear_all()
    return Removed(removed=removed)


@router.get("/stats", response_model=StatsOut)
def stats(tz: Optional[str] = None) -> dict:
    return svc.get_stats(_now(tz))


@router.get("/export.csv")
def export_csv() -> Response:
    body = "﻿" + tasks_to_csv(svc.list_tasks())
    return Response(
        content=body.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="tasks.csv"'},
    )
