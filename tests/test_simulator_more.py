"""Tests for high-occupancy simulation scenario."""
from backend.database import init_db
from backend import repository as repo
from backend.simulator import compute_simulation


def test_more_people_scenario_scales_occupancy():
    init_db()
    b = repo.list_buildings()[0]
    res = compute_simulation(b, repo.list_people(), scenario="more", people_count=20)
    assert res["metrics"]["peopleCount"] >= 30
    assert len(res["curve"]) > 5
