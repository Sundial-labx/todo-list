from __future__ import annotations

import csv
import io
from typing import Iterable

from .service import STATUS_LABELS, Task


def _cell(value: object) -> str:
    """Neutralise spreadsheet formulas (cells starting with = + - @ are executed by Excel)."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def tasks_to_csv(tasks: Iterable[Task]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "task", "status", "assignee", "due", "created", "completed"])
    for t in tasks:
        writer.writerow(
            [
                t.id,
                _cell(t.text),
                STATUS_LABELS[t.status],
                _cell(t.assignee),
                t.due.isoformat() if t.due else "",
                t.created.isoformat(timespec="minutes"),
                t.completed_at.isoformat(timespec="minutes") if t.completed_at else "",
            ]
        )
    return buf.getvalue()
