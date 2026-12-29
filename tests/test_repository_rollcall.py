"""Tests for roll call status tracking."""
from backend.database import init_db
from backend import repository as repo


def test_rollcall_status_transition_and_clear():
    init_db()
    if repo.get_active_drill():
        repo.end_drill()
    b = repo.list_buildings()[0]
    p = repo.list_people()[0]
    drl = repo.start_drill("RC Test Drill", "Fire", b["id"])
    repo.set_rollcall_status(drl["id"], p["id"], "safe")
    assert repo.get_rollcall_map(drl["id"])[p["id"]] == "safe"
    repo.clear_rollcall(drl["id"])
    assert repo.get_rollcall_map(drl["id"]) == {}
    repo.end_drill(drl["id"])
