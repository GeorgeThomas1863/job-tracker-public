import logging
from uuid import UUID

from app.admin.runs import RunAlreadyActive, launch_run
from app.config import get_settings
from app.db import session_factory
from app.enums import RunTrigger
from app.matching.run import match_user
from app.queue import MATCH_TASK, SCRAPE_TASK, queue_app
from app.scrapers.runner import run_scrape

logger = logging.getLogger(__name__)


@queue_app.periodic(cron=get_settings().scrape_cron)
@queue_app.task(name="app.tasks.daily_scrape", queueing_lock="daily_scrape")
async def daily_scrape(timestamp: int) -> None:
    await _schedule_scrape()


@queue_app.task(name=SCRAPE_TASK)
async def scrape(run_id: int) -> None:
    await run_scrape(run_id)


@queue_app.task(name=MATCH_TASK)
async def match(user_id: str) -> None:
    await match_user(UUID(user_id))


@queue_app.periodic(cron="*/10 * * * *")
@queue_app.task(name="app.tasks.retry_stalled", queueing_lock="retry_stalled")
async def retry_stalled(timestamp: int) -> None:
    await retry_stalled_jobs()


async def _schedule_scrape() -> None:
    async with session_factory() as session:
        try:
            await launch_run(session, RunTrigger.schedule)
        except RunAlreadyActive:
            logger.info("Skipped scheduled scrape because a run is already active")


async def retry_stalled_jobs() -> None:
    for job in await queue_app.job_manager.get_stalled_jobs():
        await queue_app.job_manager.retry_job(job)
