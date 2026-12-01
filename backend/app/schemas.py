from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field

from .service import MAX_ASSIGNEE, MAX_TEXT


class TaskOut(BaseModel):
    id: int
    text: str
    status: str
    status_label: str
    done: bool
    assignee: str
    due: Optional[date] = None
    created: datetime
    completed_at: Optional[datetime] = None
    prev_status: str = "todo"


class TaskCreate(BaseModel):
    text: str = Field(..., max_length=MAX_TEXT * 2)
    assignee: str = Field("", max_length=MAX_ASSIGNEE * 2)
    due: Optional[date] = None
    status: str = "todo"


class TaskPatch(BaseModel):
    """Only the fields present in the request body are changed; ``due: null`` clears the date."""

    text: Optional[str] = None
    assignee: Optional[str] = None
    due: Optional[date] = None
    status: Optional[str] = None


class ToggleBody(BaseModel):
    done: Optional[bool] = None


class StatsOut(BaseModel):
    total: int
    completed: int
    remaining: int
    todo: int
    in_progress: int
    in_review: int
    pct: int
    overdue: int
    due_today: int
    added_week: int
    completed_week: int
    progress_due_soon: int
    review_overdue: int


class Removed(BaseModel):
    removed: int
