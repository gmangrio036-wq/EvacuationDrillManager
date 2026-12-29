"""Tests for normal evacuation simulation scenario."""
from backend.database import init_db
from backend import repository as repo
from backend.simulator import compute_simulation


def test_normal_scenario_evacuates_all_people():
    init_db()
    b = repo.list_buildings()[0]
    res = compute_simulation(b, repo.list_people(), scenario="normal", people_count=20)
    assert res["metrics"]["peopleCount"] == 20
    assert res["metrics"]["evacuatedCount"] == 20
    assert res["metrics"]["stuckCount"] == 0
