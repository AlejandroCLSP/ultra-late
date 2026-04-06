"""
database.py — SQLAlchemy engine, session factory, and dependency injection.

Usage (in FastAPI route handlers):
    from app.database import get_db
    from sqlalchemy.orm import Session
    from fastapi import Depends

    @router.get("/example")
    def example(db: Session = Depends(get_db)):
        ...
"""

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


def _build_engine():
    settings = get_settings()
    url = settings.DATABASE_URL

    connect_args: dict = {}

    if url.startswith("sqlite"):
        # SQLite requires check_same_thread=False when used across threads
        # (the default FastAPI/Starlette threading model).
        connect_args["check_same_thread"] = False
        engine = create_engine(
            url,
            connect_args=connect_args,
            # Use a connection pool suited to SQLite's single-writer model
            pool_pre_ping=True,
        )

        # Enable WAL mode for SQLite — improves concurrent read performance
        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_conn, _connection_record):  # noqa: ANN001
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    else:
        # PostgreSQL / other databases
        engine = create_engine(
            url,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20,
        )

    return engine


engine = _build_engine()

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models.

    Import this in every model file:
        from app.database import Base
    """


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: yield a database session and ensure it is closed.

    Use with Depends(get_db) in route function signatures.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
