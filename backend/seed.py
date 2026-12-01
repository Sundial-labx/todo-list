"""Fill the database with demo tasks:  python seed.py"""
from datetime import date, timedelta

from app import service as svc

today = date.today()
d = lambda n: today + timedelta(days=n)  # noqa: E731

DEMO = [
    ("Finalise Q4 investor update", "Maze", d(0), "in_progress"),
    ("Review onboarding flow copy", "Amara", d(-2), "in_review"),
    ("Ship dark-mode polish pass", "Maze", d(2), "in_progress"),
    ("Reconcile November books", "Tunde", d(-1), "todo"),
    ("Book dentist appointment", "", d(5), "todo"),
    ("Record 1-minute product demo", "Maze", d(0), "todo"),
    ("Migrate tasks to SQLite", "Maze", d(-6), "done"),
    ("Write API tests", "Chidi", d(9), "todo"),
    ("Design empty states", "Amara", None, "todo"),
    ("Approve vendor contract", "Tunde", d(3), "in_review"),
]

if svc.get_service().count() == 0:
    for text, who, due, status in DEMO:
        svc.create_task(text, assignee=who, due=due, status=status)
    print(f"Seeded {len(DEMO)} tasks.")
else:
    print("Database already has tasks; nothing seeded.")
