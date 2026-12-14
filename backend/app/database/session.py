"""Database engine, session management, and health verification for SQLite & PostgreSQL."""

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import Settings


class Base(DeclarativeBase):
    """Declarative base class for SQLAlchemy ORM models."""


def _ensure_sqlite_directory(database_url: str) -> None:
    if database_url.startswith("sqlite:///"):
        raw_path = database_url.removeprefix("sqlite:///")
        if raw_path and raw_path != ":memory:":
            Path(raw_path).expanduser().resolve().parent.mkdir(
                parents=True, exist_ok=True
            )


def create_db_engine(settings: Settings) -> Engine:
    """Create a SQLAlchemy engine configured for SQLite (local) or PostgreSQL (Vercel)."""
    db_url = settings.resolved_database_url
    if not db_url:
        raise ValueError(
            settings.database_configuration_error
            or "Database URL is not configured."
        )
    if settings.is_production and db_url.startswith("sqlite"):
        raise ValueError(
            "SQLite is disabled in production/Vercel. Configure a valid PostgreSQL URL."
        )
    _ensure_sqlite_directory(db_url)

    is_sqlite = db_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    engine_kwargs = {
        "connect_args": connect_args,
        "pool_pre_ping": True,
    }
    if not is_sqlite and settings.is_vercel:
        # Avoid holding idle connections across serverless function freezes.
        engine_kwargs["poolclass"] = NullPool

    engine = create_engine(db_url, **engine_kwargs)

    if is_sqlite:
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a SQLAlchemy session factory bound to the given engine."""
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db(engine: Engine) -> None:
    """Create database tables if they do not yet exist."""
    # Import models to guarantee metadata registration before create_all.
    import app.models.comparison_job  # noqa: F401
    import app.models.workspace_state  # noqa: F401

    Base.metadata.create_all(bind=engine)


def check_db_health(engine: Engine) -> bool:
    """Execute a lightweight query to confirm database responsiveness."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def get_db_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Yield a managed SQLAlchemy session for FastAPI route dependencies."""
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
