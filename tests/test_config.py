"""Tests for backend configuration helpers."""
from backend import config


def test_default_database_url_is_postgres():
    url = config.get_database_url()
    assert url.startswith("postgresql")


def test_api_port_is_int():
    port = config.get_api_port()
    assert isinstance(port, int) and port > 0
