import logging

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.runs import RunAlreadyActive, create_run
from app.enums import RunStatus, RunTrigger
from app.models import ScrapeRun
from app.queue import defer_scrape
from app.tasks import _schedule_scrape


@pytest.mark.parametrize("status", [RunStatus.queued, RunStatus.running, RunStatus.stopping])
async def test_creating_a_run_reports_an_active_run(
    db_session: AsyncSession, status: RunStatus
) -> None:
    db_session.add(ScrapeRun(trigger=RunTrigger.manual, status=status))
    await db_session.commit()
    with pytest.raises(RunAlreadyActive):
        await create_run(db_session, RunTrigger.schedule)
    assert await db_session.scalar(select(func.count()).select_from(ScrapeRun)) == 1


async def test_creating_a_run_after_a_finished_run(db_session: AsyncSession) -> None:
    db_session.add(ScrapeRun(trigger=RunTrigger.manual, status=RunStatus.finished))
    await db_session.commit()
    run = await create_run(db_session, RunTrigger.schedule)
    await db_session.commit()
    assert run.id is not None
    assert run.status == RunStatus.queued
    assert run.trigger == RunTrigger.schedule


async def test_daily_scrape_logs_and_skips_an_active_run(
    db_session: AsyncSession, caplog: pytest.LogCaptureFixture
) -> None:
    run = ScrapeRun(trigger=RunTrigger.manual, status=RunStatus.running)
    db_session.add(run)
    await db_session.commit()
    await defer_scrape(run.id)
    with caplog.at_level(logging.INFO, logger="app.tasks"):
        await _schedule_scrape()
    assert "Skipped scheduled scrape" in caplog.text
    assert await db_session.scalar(select(func.count()).select_from(ScrapeRun)) == 1


async def test_daily_scrape_replaces_a_run_left_active_by_a_crash(db_session: AsyncSession) -> None:
    db_session.add(ScrapeRun(trigger=RunTrigger.schedule, status=RunStatus.running))
    await db_session.commit()
    await _schedule_scrape()
    statuses = await db_session.scalars(select(ScrapeRun.status).order_by(ScrapeRun.id))
    assert list(statuses) == [RunStatus.failed, RunStatus.queued]
