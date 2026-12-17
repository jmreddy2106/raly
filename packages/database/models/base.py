"""SQLAlchemy base, engine, and session management for Raly."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

DEFAULT_DATABASE_URL = "postgresql+psycopg://raly:change-this-local-password@localhost:5432/raly"


class Base(DeclarativeBase):
    """Declarative base for all Raly database models."""


def get_database_url(database_url: str | None = None) -> str:
    """Resolve database URL from argument or DATABASE_URL environment variable."""
    return database_url or os.getenv("DATABASE_URL") or DEFAULT_DATABASE_URL


def create_db_engine(database_url: str | None = None, echo: bool = False) -> Engine:
    """Create a SQLAlchemy engine for PostgreSQL or SQLite."""
    url = get_database_url(database_url)
    if url.startswith("sqlite"):
        kwargs: dict[str, object] = {
            "connect_args": {"check_same_thread": False},
        }
        if url == "sqlite:///:memory:":
            kwargs["poolclass"] = StaticPool
        return create_engine(url, echo=echo, **kwargs)
    return create_engine(url, echo=echo, pool_pre_ping=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a configured sessionmaker bound to the given engine."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_database(engine: Engine) -> None:
    """Initialize pgvector extension (on PostgreSQL) and create all tables."""
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE paper_reviews "
                    "ADD COLUMN IF NOT EXISTS domain_context JSONB"
                )
            )
            conn.execute(
                text(
                    "ALTER TABLE paper_reviews "
                    "ADD COLUMN IF NOT EXISTS document_type_context JSONB"
                )
            )
    elif engine.dialect.name == "sqlite":
        with engine.begin() as conn:
            cols = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(paper_reviews)")).fetchall()
            }
            if "document_type_context" not in cols:
                conn.execute(
                    text("ALTER TABLE paper_reviews ADD COLUMN document_type_context JSON")
                )


@contextmanager
def session_scope(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """Provide a transactional scope around a series of database operations."""
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
