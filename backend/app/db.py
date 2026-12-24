from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.limits import MAX_BOARDS_AT_ONCE, MAX_JOBS_AT_ONCE, MAX_TASKS_AT_ONCE

# One connection per board being saved and per job being matched, plus spares for short reads.
BOARD_CONNECTIONS = MAX_BOARDS_AT_ONCE
MATCHER_CONNECTIONS = MAX_JOBS_AT_ONCE * MAX_TASKS_AT_ONCE
SPARE_CONNECTIONS = 5
POOL_SIZE = 10
MAX_OVERFLOW = BOARD_CONNECTIONS + MATCHER_CONNECTIONS + SPARE_CONNECTIONS - POOL_SIZE

engine = create_async_engine(
    get_settings().database_url,
    pool_pre_ping=True,
    pool_size=POOL_SIZE,
    max_overflow=MAX_OVERFLOW,
)
session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


DbSession = Annotated[AsyncSession, Depends(get_session)]
