from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, List, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, Path, Query, Response

from . import registry
from . import service as svc
from .accounts import User
from .deps import current_user
from .errors import ValidationError
from .export import tasks_to_csv
from .schemas import (
    ItemCreate,
    ListCreate,
    ListOut,
    ListPatch,
    Removed,
    StatsOut,
    TaskCreate,
    TaskOut,
    TaskPatch,
    ToggleBody,
)

# ============================================================
# ROUTERS
# ============================================================

# Public endpoints: must never expose tenant data.
public_router = APIRouter(prefix="/api")

# Protected endpoints: every route requires an authenticated session.
#
# Keep the router-level dependency as a security safeguard.
# Individual endpoints also inject current_user to obtain the
# authenticated user's identity.
router = APIRouter(
    prefix="/api",
    dependencies=[Depends(current_user)],
)


# ============================================================
# VALIDATED IDENTIFIERS
# ============================================================

ItemId = Annotated[
    int,
    Path(ge=1, le=svc.MAX_ID),
]

ListId = Annotated[
    int,
    Path(ge=1, le=svc.MAX_ID),
]


# ============================================================
# SHARED HELPERS
# ============================================================


def _now(tz: Optional[str]) -> Optional[datetime]:
    """
    Return the current time in the visitor's timezone.

    Returns None when no timezone is supplied.
    """
    if not tz:
        return None

    try:
        return datetime.now(ZoneInfo(tz)).replace(tzinfo=None, microsecond=0)

    except (
        ZoneInfoNotFoundError,
        ValueError,
        KeyError,
    ):
        raise ValidationError(f"Unknown timezone {tz!r}.")


def _out(task: svc.Task) -> TaskOut:
    """Convert the internal task object to the public API schema."""
    return TaskOut(**task.to_dict())


def _require_list(user_id: int, list_id: int):
    """
    Retrieve a list only if it belongs to the authenticated user.

    The repository must return NotFound for inaccessible lists.
    """
    return registry.lists().get(user_id, list_id)


def _require_item(user_id: int, list_id: int, item_id: int):
    """
    Retrieve an item only if:
      1. The parent list belongs to the authenticated user.
      2. The item belongs to that user.
      3. The item belongs to the requested list.

    This prevents cross-tenant and cross-list access.
    """
    _require_list(user_id, list_id)

    item = registry.tasks().get_task(user_id, item_id)

    if item.list_id != list_id:
        # Do not disclose whether the item exists elsewhere.
        raise svc.NotFound("Item not found.")

    return item


# ============================================================
# PUBLIC ENDPOINTS
# ============================================================


@public_router.get("/health")
def health() -> dict:
    """
    Application health check.

    Does not return user information, list data or task data.
    """
    return {
        "status": "ok",
        "db": registry.get_database().backend,
    }


# ============================================================
# TASK ENDPOINTS
# ============================================================

# These endpoints preserve your existing task functionality.
# Every operation is scoped to the authenticated user.


@router.get(
    "/tasks",
    response_model=List[TaskOut],
)
def list_tasks(
    user: User = Depends(current_user),
    status: Optional[List[str]] = Query(None),
    done: Optional[bool] = None,
    q: str = "",
    assignee: Optional[str] = None,
    overdue: bool = False,
    due_from: Optional[date] = None,
    due_to: Optional[date] = None,
    list_id: Optional[int] = Query(
        None,
        ge=1,
        le=svc.MAX_ID,
    ),
    sort: str = "newest",
    limit: Optional[int] = Query(None, ge=1),
    tz: Optional[str] = None,
) -> List[TaskOut]:

    now = _now(tz)

    # If a list filter is supplied, verify list ownership first.
    if list_id is not None:
        _require_list(user.id, list_id)

    tasks = registry.tasks().list_tasks(
        user.id,
        status=status,
        done=done,
        query=q,
        assignee=assignee,
        overdue=overdue,
        due_from=due_from,
        due_to=due_to,
        list_id=list_id,
        sort=sort,
        limit=limit,
        today=now.date() if now else None,
    )

    return [_out(task) for task in tasks]


@router.post(
    "/tasks",
    response_model=TaskOut,
    status_code=201,
)
def create_task(
    body: TaskCreate,
    user: User = Depends(current_user),
) -> TaskOut:

    # A supplied list_id must belong to this user.
    if body.list_id is not None:
        _require_list(user.id, body.list_id)

    task = registry.tasks().create_task(
        user.id,
        body.text,
        assignee=body.assignee,
        due=body.due,
        status=body.status,
        list_id=body.list_id,
    )

    return _out(task)


@router.get(
    "/tasks/{task_id}",
    response_model=TaskOut,
)
def get_task(
    task_id: ItemId,
    user: User = Depends(current_user),
) -> TaskOut:

    return _out(registry.tasks().get_task(user.id, task_id))


@router.patch(
    "/tasks/{task_id}",
    response_model=TaskOut,
)
def update_task(
    task_id: ItemId,
    body: TaskPatch,
    user: User = Depends(current_user),
) -> TaskOut:

    fields = {name: getattr(body, name) for name in body.model_fields_set}

    # Prevent moving a task into another user's list.
    if fields.get("list_id") is not None:
        _require_list(user.id, fields["list_id"])

    return _out(
        registry.tasks().update_task(
            user.id,
            task_id,
            **fields,
        )
    )


@router.post(
    "/tasks/{task_id}/toggle",
    response_model=TaskOut,
)
def toggle_task(
    task_id: ItemId,
    body: Optional[ToggleBody] = None,
    user: User = Depends(current_user),
) -> TaskOut:

    return _out(
        registry.tasks().toggle_done(
            user.id,
            task_id,
            body.done if body else None,
        )
    )


@router.delete(
    "/tasks/{task_id}",
    response_model=TaskOut,
)
def delete_task(
    task_id: ItemId,
    user: User = Depends(current_user),
) -> TaskOut:

    return _out(
        registry.tasks().delete_task(
            user.id,
            task_id,
        )
    )


@router.delete(
    "/tasks",
    response_model=Removed,
)
def clear_tasks(
    scope: str = Query(
        ...,
        pattern="^(completed|all)$",
    ),
    user: User = Depends(current_user),
) -> Removed:

    service = registry.tasks()

    if scope == "completed":
        removed = service.clear_completed(user.id)
    else:
        removed = service.clear_all(user.id)

    return Removed(removed=removed)


@router.get(
    "/stats",
    response_model=StatsOut,
)
def stats(
    tz: Optional[str] = None,
    user: User = Depends(current_user),
) -> dict:

    return registry.tasks().get_stats(
        user.id,
        _now(tz),
    )


@router.get("/export.csv")
def export_csv(
    user: User = Depends(current_user),
) -> Response:

    tasks = registry.tasks().list_tasks(user.id)

    body = "\ufeff" + tasks_to_csv(tasks)

    return Response(
        content=body.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": ('attachment; filename="tasks.csv"')},
    )


# ============================================================
# LIST ENDPOINTS
# ============================================================


@router.get(
    "/lists",
    response_model=List[ListOut],
)
def list_lists(
    user: User = Depends(current_user),
) -> List[dict]:

    lists = registry.lists().list_for(user.id)

    return [item.to_dict() for item in lists]


@router.post(
    "/lists",
    response_model=ListOut,
    status_code=201,
)
def create_list(
    body: ListCreate,
    user: User = Depends(current_user),
) -> dict:

    return (
        registry.lists()
        .create(
            user.id,
            body.name,
        )
        .to_dict()
    )


@router.get(
    "/lists/{list_id}",
    response_model=ListOut,
)
def get_list(
    list_id: ListId,
    user: User = Depends(current_user),
) -> dict:

    return _require_list(
        user.id,
        list_id,
    ).to_dict()


@router.patch(
    "/lists/{list_id}",
    response_model=ListOut,
)
def rename_list(
    list_id: ListId,
    body: ListPatch,
    user: User = Depends(current_user),
) -> dict:

    # Ownership must be checked by the service itself too.
    return (
        registry.lists()
        .rename(
            user.id,
            list_id,
            body.name,
        )
        .to_dict()
    )


@router.delete(
    "/lists/{list_id}",
    response_model=ListOut,
)
def delete_list(
    list_id: ListId,
    user: User = Depends(current_user),
) -> dict:

    # The service should delete the list and its items
    # transactionally, using both user_id and list_id.
    return (
        registry.lists()
        .delete(
            user.id,
            list_id,
        )
        .to_dict()
    )


# ============================================================
# LIST ITEM ENDPOINTS
# ============================================================


@router.get(
    "/lists/{list_id}/items",
    response_model=List[TaskOut],
)
def list_items(
    list_id: ListId,
    user: User = Depends(current_user),
) -> List[TaskOut]:

    _require_list(user.id, list_id)

    items = registry.tasks().list_tasks(
        user.id,
        list_id=list_id,
    )

    # Open items first; completed items at the bottom.
    items = sorted(
        items,
        key=lambda item: (
            item.done,
            item.id,
        ),
    )

    return [_out(item) for item in items]


@router.post(
    "/lists/{list_id}/items",
    response_model=TaskOut,
    status_code=201,
)
def create_item(
    list_id: ListId,
    body: ItemCreate,
    user: User = Depends(current_user),
) -> TaskOut:

    _require_list(user.id, list_id)

    item = registry.tasks().create_task(
        user.id,
        body.text,
        list_id=list_id,
    )

    return _out(item)


@router.get(
    "/lists/{list_id}/items/{item_id}",
    response_model=TaskOut,
)
def get_item(
    list_id: ListId,
    item_id: ItemId,
    user: User = Depends(current_user),
) -> TaskOut:

    return _out(
        _require_item(
            user.id,
            list_id,
            item_id,
        )
    )


@router.patch(
    "/lists/{list_id}/items/{item_id}",
    response_model=TaskOut,
)
def update_item(
    list_id: ListId,
    item_id: ItemId,
    body: TaskPatch,
    user: User = Depends(current_user),
) -> TaskOut:

    _require_item(
        user.id,
        list_id,
        item_id,
    )

    fields = {name: getattr(body, name) for name in body.model_fields_set}

    # An item cannot be moved through this endpoint.
    if "list_id" in fields and fields["list_id"] != list_id:
        raise ValidationError("Changing an item's parent list is not permitted.")

    fields.pop("list_id", None)

    return _out(
        registry.tasks().update_task(
            user.id,
            item_id,
            **fields,
        )
    )


@router.post(
    "/lists/{list_id}/items/{item_id}/toggle",
    response_model=TaskOut,
)
def toggle_item(
    list_id: ListId,
    item_id: ItemId,
    body: Optional[ToggleBody] = None,
    user: User = Depends(current_user),
) -> TaskOut:

    _require_item(
        user.id,
        list_id,
        item_id,
    )

    return _out(
        registry.tasks().toggle_done(
            user.id,
            item_id,
            body.done if body else None,
        )
    )


@router.delete(
    "/lists/{list_id}/items/{item_id}",
    response_model=TaskOut,
)
def delete_item(
    list_id: ListId,
    item_id: ItemId,
    user: User = Depends(current_user),
) -> TaskOut:

    _require_item(
        user.id,
        list_id,
        item_id,
    )

    return _out(
        registry.tasks().delete_task(
            user.id,
            item_id,
        )
    )
