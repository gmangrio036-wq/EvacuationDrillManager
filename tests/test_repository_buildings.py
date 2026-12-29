"""Tests for building repository CRUD."""
from backend.database import init_db
from backend import repository as repo


def test_create_update_delete_building():
    init_db()
    created = repo.create_building("Test Annex Z", "Temporary test facility")
    assert created["name"] == "Test Annex Z"
    updated = repo.update_building(created["id"], "Test Annex Z2", "Updated")
    assert updated["name"] == "Test Annex Z2"
    repo.delete_building(created["id"])
    assert repo.get_building(created["id"]) is None
