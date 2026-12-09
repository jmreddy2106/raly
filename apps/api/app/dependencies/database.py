"""Database session dependency for FastAPI routes."""

from __future__ import annotations

import os
from collections.abc import Iterator
from functools import lru_cache

from packages.database.models.base import (
    create_db_engine,
    create_session_factory,
    init_database,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    url = os.getenv("DATABASE_URL")
    engine = create_db_engine(url)
    init_database(engine)
    return engine


def get_session_factory() -> sessionmaker[Session]:
    return create_session_factory(get_engine())


def get_db() -> Iterator[Session]:
    """Yield a transactional SQLAlchemy session per request."""
    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
