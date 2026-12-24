import logging
from uuid import UUID

import procrastinate
from procrastinate.exceptions import AlreadyEnqueued
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings

logger = logging.getLogger(__name__)
SCRAPE_TASK = "app.tasks.scrape"
MATCH_TASK = "app.tasks.match"
# A task is unfinished while it waits or runs.
UNFINISHED_TASK = text("""
    SELECT EXISTS (
        SELECT 1 FROM procrastinate_jobs
        WHERE task_name = :task AND status IN ('todo', 'doing')
        AND args ->> CAST(:argument AS text) = :value
    )
""")
queue_app = procrastinate.App(
    connector=procrastinate.PsycopgConnector(conninfo=get_settings().postgres_dsn),
    import_paths=["app.tasks"],
)


async def defer_scrape(run_id: int) -> int | None:
    return await _defer_once(SCRAPE_TASK, f"scrape:{run_id}", {"run_id": run_id})


async def defer_match(user_id: UUID | str) -> int | None:
    return await _defer_once(MATCH_TASK, f"match:{user_id}", {"user_id": str(user_id)})


async def has_unfinished_scrape(session: AsyncSession, run_id: int) -> bool:
    return await _has_unfinished_task(session, SCRAPE_TASK, "run_id", str(run_id))


async def has_unfinished_match(session: AsyncSession, user_id: UUID) -> bool:
    return await _has_unfinished_task(session, MATCH_TASK, "user_id", str(user_id))


async def _has_unfinished_task(session: AsyncSession, task: str, argument: str, value: str) -> bool:
    values = {"task": task, "argument": argument, "value": value}
    return await session.scalar(UNFINISHED_TASK, values)


async def _defer_once(task: str, key: str, arguments: dict[str, object]) -> int | None:
    try:
        return await queue_app.configure_task(task, lock=key, queueing_lock=key).defer_async(
            **arguments
        )
    except AlreadyEnqueued:
        logger.info("Skipped duplicate waiting task %s for %s", task, key)
        return None
