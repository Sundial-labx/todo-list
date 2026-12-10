from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from .database import MAX_LIST_NAME
from .service import MAX_ASSIGNEE, MAX_TEXT

# Length caps here only bound the payload (2x the real limit). The real rules and their friendly
# messages live in the service layer.


# ---------------------------------------------------------------------------
# Tasks / items
# ---------------------------------------------------------------------------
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
    list_id: Optional[int] = None


class TaskCreate(BaseModel):
    text: str = Field(..., max_length=MAX_TEXT * 2)
    assignee: str = Field("", max_length=MAX_ASSIGNEE * 2)
    due: Optional[date] = None
    status: str = "todo"
    list_id: Optional[int] = Field(None, ge=1)


class TaskPatch(BaseModel):
    """Only the fields present in the request body are changed; ``due: null`` clears the date."""

    text: Optional[str] = None
    assignee: Optional[str] = None
    due: Optional[date] = None
    status: Optional[str] = None
    list_id: Optional[int] = Field(None, ge=1)


class ItemCreate(BaseModel):
    """A new item inside a list; the list comes from the URL."""

    text: str = Field(..., max_length=MAX_TEXT * 2)


class ToggleBody(BaseModel):
    done: Optional[bool] = None


# ---------------------------------------------------------------------------
# Lists
# ---------------------------------------------------------------------------
class ListCreate(BaseModel):
    name: str = Field(..., max_length=MAX_LIST_NAME * 2)


class ListPatch(BaseModel):
    name: str = Field(..., max_length=MAX_LIST_NAME * 2)


class ListOut(BaseModel):
    # extra="allow": any additional keys the list's to_dict() returns (item counts, etc.)
    # pass through to the client instead of being dropped or causing an error.
    model_config = ConfigDict(extra="allow")

    id: int
    name: str
    created: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Stats / misc
# ---------------------------------------------------------------------------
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
