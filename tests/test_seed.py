"""Tests for idempotent seed data."""
from backend.database import init_db
from backend import repository as repo


def test_seed_populates_default_facilities_and_people():
    init_db()
    buildings = repo.list_buildings()
    people = repo.list_people()
    assert len(buildings) >= 2
    assert len(people) >= 7
