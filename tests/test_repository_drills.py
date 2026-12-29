"""Tests for drill start/end lifecycle."""
from backend.database import init_db
from backend import repository as repo


def test_drill_start_and_end_lifecycle():
    init_db()
    if repo.get_active_drill():
        repo.end_drill()
    b = repo.list_buildings()[0]
    drl = repo.start_drill("Unit Test Drill", "Evacuation", b["id"], "notes")
    assert drl["isActive"] is True
    assert repo.get_active_drill()["id"] == drl["id"]
    ended = repo.end_drill(drl["id"])
    assert ended["isActive"] is False
    assert repo.get_active_drill() is None
