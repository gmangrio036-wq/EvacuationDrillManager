"""Tests for blocked-exit rerouting simulation."""
from backend.database import init_db
from backend import repository as repo
from backend.simulator import compute_simulation


def test_blocked_exit_reroutes_people():
    init_db()
    b = repo.list_buildings()[0]
    res = compute_simulation(b, repo.list_people(), scenario="blocked", people_count=20)
    assert res["blockedExitId"] is not None
    assert res["blockedExitName"] != ""
    assert res["blockedExitName"] not in res["metrics"]["exitBreakdown"]
