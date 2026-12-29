"""Configuration loaded from environment variables / .env file."""
from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def get_database_url() -> str:
    """Return the configured PostgreSQL connection URL."""
    return os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/evacuation_drill_db",
    )


def use_sqlite_fallback() -> bool:
    """Whether to fall back to local SQLite when PostgreSQL is unreachable."""
    return os.getenv("USE_SQLITE_FALLBACK", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def get_sqlite_fallback_path() -> Path:
    rel = os.getenv("SQLITE_FALLBACK_PATH", "data/evacuation_fallback.db")
    p = Path(rel)
    if not p.is_absolute():
        p = BASE_DIR / p
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def get_api_host() -> str:
    return os.getenv("API_HOST", "127.0.0.1")


def get_api_port() -> int:
    try:
        return int(os.getenv("API_PORT", "8000"))
    except ValueError:
        return 8000
