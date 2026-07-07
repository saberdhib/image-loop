"""Database bootstrap: create the pgvector extension, tables and ANN indexes.

For the MVP we create schema on startup (idempotent). A real migration tool
(Alembic) would slot in here later without changing callers.
"""
from __future__ import annotations

from sqlalchemy import text

from app.db.models import Base
from app.db.session import engine


async def init_db() -> None:
    async with engine.begin() as conn:
        # pgvector must exist before the Vector columns / indexes are created.
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)
