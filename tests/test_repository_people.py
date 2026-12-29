"""Tests for people registry CRUD."""
from backend.database import init_db
from backend import repository as repo


def test_create_and_remove_person():
    init_db()
    b = repo.list_buildings()[0]
    f = b["floors"][0]
    r = f["rooms"][0]
    p = repo.create_person("Test Occupant", "Visitor", b["id"], f["id"], r["id"], needs_help=True)
    assert any(x["id"] == p["id"] and x["needsHelp"] for x in repo.list_people())
    repo.delete_person(p["id"])
    assert all(x["id"] != p["id"] for x in repo.list_people())
