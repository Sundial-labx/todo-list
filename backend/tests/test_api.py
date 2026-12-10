from __future__ import annotations

import os
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app import service as svc
from app.main import app


@pytest.fixture(params=["sqlite", "postgres"])
def client(request, tmp_path):
    if request.param == "postgres":
        url = os.environ.get("TEST_DATABASE_URL")
        if not url:
            pytest.skip("set TEST_DATABASE_URL to run the Postgres tests")
        service = svc.configure(database_url=url)
        service.clear_all()  # start every test from an empty table
    else:
        svc.configure(tmp_path / "tasks.db")
    with TestClient(app) as c:
        yield c


def make(client, text="Write report", **extra):
    r = client.post("/api/tasks", json={"text": text, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_create_and_get(client):
    t = make(
        client, "  Buy   milk ", assignee="Ada", due="2026-12-01", status="In Progress"
    )
    assert t["text"] == "Buy milk"
    assert t["status"] == "in_progress" and t["status_label"] == "In Progress"
    assert client.get(f"/api/tasks/{t['id']}").json()["assignee"] == "Ada"


def test_validation_errors(client):
    assert client.post("/api/tasks", json={"text": "   "}).status_code == 422
    assert (
        client.post("/api/tasks", json={"text": "x", "status": "nope"}).status_code
        == 422
    )
    assert client.get("/api/tasks/999999999").status_code == 404
    assert client.get("/api/stats?tz=Not/AZone").status_code == 422


def test_patch_only_changes_sent_fields_and_clears_due(client):
    t = make(client, "A", assignee="Bo", due="2026-12-01")
    r = client.patch(f"/api/tasks/{t['id']}", json={"text": "B"}).json()
    assert r["text"] == "B" and r["assignee"] == "Bo" and r["due"] == "2026-12-01"
    r = client.patch(f"/api/tasks/{t['id']}", json={"due": None}).json()
    assert r["due"] is None
    assert client.patch(f"/api/tasks/{t['id']}", json={}).status_code == 422


def test_toggle_restores_previous_status(client):
    t = make(client, "A", status="in_review")
    done = client.post(f"/api/tasks/{t['id']}/toggle").json()
    assert done["done"] and done["completed_at"]
    back = client.post(f"/api/tasks/{t['id']}/toggle", json={"done": False}).json()
    assert back["status"] == "in_review" and back["completed_at"] is None


def test_filters_and_sort(client):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    make(client, "Zebra", due=yesterday)
    make(client, "apple", assignee="Mo")
    make(client, "Mango", status="done")
    assert [t["text"] for t in client.get("/api/tasks?sort=name").json()] == [
        "apple",
        "Mango",
        "Zebra",
    ]
    assert [t["text"] for t in client.get("/api/tasks?overdue=true").json()] == [
        "Zebra"
    ]
    assert [t["text"] for t in client.get("/api/tasks?done=true").json()] == ["Mango"]
    assert [t["text"] for t in client.get("/api/tasks?q=mo").json()] == ["apple"]
    assert len(client.get("/api/tasks?status=todo&status=done").json()) == 3


def test_stats_and_clear(client):
    make(client, "a")
    b = make(client, "b")
    client.post(f"/api/tasks/{b['id']}/toggle")
    s = client.get("/api/stats?tz=Africa/Lagos").json()
    assert (s["total"], s["completed"], s["remaining"], s["pct"]) == (2, 1, 1, 50)
    assert client.delete("/api/tasks?scope=completed").json() == {"removed": 1}
    assert client.delete("/api/tasks?scope=all").json() == {"removed": 1}
    assert client.get("/api/tasks").json() == []
    assert client.delete("/api/tasks?scope=bogus").status_code == 422


def test_delete_and_export_neutralises_formulas(client):
    t = make(client, '=HYPERLINK("x")')
    csv_text = client.get("/api/export.csv").text
    assert "'=HYPERLINK" in csv_text
    assert client.delete(f"/api/tasks/{t['id']}").json()["id"] == t["id"]
    assert client.delete(f"/api/tasks/{t['id']}").status_code == 404


def test_health_reports_backend(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["db"] in ("sqlite", "postgres")
