"""Async database engine and session factory.

Supports both SQLite (desktop) and PostgreSQL (cloud) via DATABASE_URL.
- SQLite:  sqlite+aiosqlite:///./nativemind.db
- Postgres: postgresql+asyncpg://user:pass@host/dbname
"""

import os
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from ..config import settings


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


# Use settings.DATABASE_URL (which respects env vars via pydantic-settings)
DATABASE_URL = settings.DATABASE_URL

# Engine kwargs differ by backend
_engine_kwargs = {
    "echo": False,
    "pool_pre_ping": True,
}

# PostgreSQL benefits from pool settings; SQLite does not
if DATABASE_URL.startswith("postgresql"):
    _engine_kwargs["pool_size"] = 5
    _engine_kwargs["max_overflow"] = 10

engine = create_async_engine(
    DATABASE_URL,
    **_engine_kwargs,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncSession:
    """Yield an async database session, closed after use."""
    async with async_session_factory() as session:
        yield session


async def init_db():
    """Create all tables defined via Base.metadata."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
