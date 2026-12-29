"""Database engine & session management (PostgreSQL primary, optional SQLite fallback)."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from backend.config import get_database_url, get_sqlite_fallback_path, use_sqlite_fallback
from backend.models import Base

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None
_db_info: dict[str, str | bool] = {
    "dialect": "uninitialized",
    "is_postgres": False,
    "is_fallback": False,
    "target": "",
    "error": "",
}


def _mask_url(url: str) -> str:
    if "@" not in url or "://" not in url:
        return url
    scheme, rest = url.split("://", 1)
    creds, host = rest.rsplit("@", 1)
    if ":" in creds:
        user = creds.split(":", 1)[0]
        return f"{scheme}://{user}:***@{host}"
    return f"{scheme}://***@{host}"


def _enable_sqlite_fks(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def init_db(force_url: str | None = None) -> dict[str, str | bool]:
    """Initialize SQLAlchemy engine, create schema, and seed defaults if empty."""
    global _engine, _SessionLocal, _db_info

    pg_url = force_url or get_database_url()
    try:
        eng = create_engine(
            pg_url,
            pool_pre_ping=True,
            pool_recycle=1800,
            connect_args={"connect_timeout": 4} if pg_url.startswith("postgresql") else {},
        )
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        if pg_url.startswith("sqlite"):
            _enable_sqlite_fks(eng)
        _engine = eng
        is_pg = eng.dialect.name == "postgresql"
        _db_info = {
            "dialect": eng.dialect.name,
            "is_postgres": is_pg,
            "is_fallback": False,
            "target": _mask_url(pg_url),
            "error": "",
        }
    except Exception as exc:
        if not use_sqlite_fallback() or force_url is not None:
            _db_info = {
                "dialect": "disconnected",
                "is_postgres": False,
                "is_fallback": False,
                "target": _mask_url(pg_url),
                "error": str(exc),
            }
            raise
        sqlite_path = get_sqlite_fallback_path()
        sqlite_url = f"sqlite:///{sqlite_path.as_posix()}"
        eng = create_engine(sqlite_url, connect_args={"check_same_thread": False})
        _enable_sqlite_fks(eng)
        _engine = eng
        _db_info = {
            "dialect": "sqlite",
            "is_postgres": False,
            "is_fallback": True,
            "target": f"sqlite:///{sqlite_path.name}",
            "error": f"PostgreSQL unreachable ({exc.__class__.__name__}: {str(exc)[:140]})",
        }

    Base.metadata.create_all(bind=_engine)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)

    # Seed initial fictional training data if database is empty
    from backend.seed import seed_if_empty

    with session_scope() as session:
        seed_if_empty(session)

    return dict(_db_info)


def ensure_db() -> dict[str, str | bool]:
    if _engine is None or _SessionLocal is None:
        return init_db()
    return dict(_db_info)


def get_db_info() -> dict[str, str | bool]:
    return ensure_db()


def test_postgres_connection(url: str) -> tuple[bool, str]:
    """Test an arbitrary PostgreSQL URL without disrupting the active session."""
    try:
        eng = create_engine(
            url,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 4} if url.startswith("postgresql") else {},
        )
        with eng.connect() as conn:
            ver = conn.execute(text("SELECT version()")).scalar() if url.startswith("postgresql") else "OK"
        eng.dispose()
        return True, str(ver)
    except Exception as exc:
        return False, str(exc)


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    ensure_db()
    assert _SessionLocal is not None
    session = _SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_session() -> Generator[Session, None, None]:
    """FastAPI dependency generator."""
    ensure_db()
    assert _SessionLocal is not None
    session = _SessionLocal()
    try:
        yield session
    finally:
        session.close()
