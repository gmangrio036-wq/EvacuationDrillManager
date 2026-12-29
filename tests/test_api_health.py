"""Tests for FastAPI route registration."""
from backend.api import app


def test_api_exposes_core_endpoints():
    paths = {r.path for r in app.routes}
    for expected in ("/health", "/dashboard", "/buildings", "/people", "/drills", "/simulate"):
        assert expected in paths
