"""Tests for SQLAlchemy ORM model metadata."""
from backend.models import Base


def test_all_expected_tables_registered():
    tables = set(Base.metadata.tables.keys())
    expected = {
        "app_settings",
        "buildings",
        "floors",
        "rooms",
        "exit_points",
        "assembly_points",
        "people",
        "drills",
        "rollcall_entries",
        "instructions",
        "event_logs",
        "simulation_runs",
    }
    assert expected.issubset(tables)
