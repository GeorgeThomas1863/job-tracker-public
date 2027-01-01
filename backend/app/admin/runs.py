from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.companies import board_response
from app.db import engine
from app.enums import ACTIVE_RUN_STATUSES, RunStatus, RunTrigger
from app.models import Company, ScrapeRun, ScrapeRunBoard
from app.models.base import utc_now
from app.models.runs import ONE_ACTIVE_RUN_INDEX
from app.pages import fetch_page
from app.presets.service import require_presets
from app.queue import defer_scrape, has_unfinished_scrape
from app.schemas import admin as schemas
from app.schemas.common import Page

LAUNCH_LOCK = 84237914


class RunAlreadyActive(Exception):
    pass


async def start_run(session: AsyncSession, preset_id: int | None) -> schemas.Run:
    if preset_id is not None:
        await require_presets(session, [preset_id])
    try:
        run = await launch_run(session, RunTrigger.manual, preset_id)
    except RunAlreadyActive as error:
        raise HTTPException(409, str(error)) from error
    return schemas.Run.model_validate(run)


async def launch_run(
    session: AsyncSession, trigger: RunTrigger, preset_id: int | None = None
) -> ScrapeRun:
    """Creates, commits and queues a run, first failing any run a crash left active."""
    async with _hold_launch_lock():
        await _fail_abandoned_runs(session)
        run = await create_run(session, trigger, preset_id)
        await session.commit()
        await _queue_run(session, run)
    return run


async def create_run(
    session: AsyncSession, trigger: RunTrigger, preset_id: int | None = None
) -> ScrapeRun:
    run = ScrapeRun(trigger=trigger, preset_id=preset_id)
    try:
        async with session.begin_nested():
            session.add(run)
            await session.flush()
    except IntegrityError as error:
        if error.orig.diag.constraint_name == ONE_ACTIVE_RUN_INDEX:
            raise RunAlreadyActive("A scrape run is already active") from error
        raise
    return run


async def list_runs(session: AsyncSession, page: int) -> Page[schemas.Run]:
    rows, total = await fetch_page(session, select(ScrapeRun), page, ScrapeRun.id.desc())
    items = [schemas.Run.model_validate(run) for (run,) in rows]
    return Page(items=items, total=total, page=page)


async def get_run(session: AsyncSession, run_id: int) -> schemas.RunDetail:
    run = await _require_run(session, run_id)
    rows = await session.execute(
        select(ScrapeRunBoard, Company.name)
        .join(Company)
        .where(ScrapeRunBoard.run_id == run_id)
        .order_by(ScrapeRunBoard.id)
    )
    boards = [board_response(result, company_name) for result, company_name in rows]
    return schemas.RunDetail(run=schemas.Run.model_validate(run), boards=boards)


async def stop_run(session: AsyncSession, run_id: int) -> schemas.Run:
    run = await _require_run(session, run_id)
    # A conditional update, so a run that finishes at this moment is not reopened.
    await session.execute(
        update(ScrapeRun)
        .where(
            ScrapeRun.id == run_id,
            ScrapeRun.status.in_((RunStatus.queued, RunStatus.running)),
        )
        .values(status=RunStatus.stopping)
    )
    await session.commit()
    await session.refresh(run)
    return schemas.Run.model_validate(run)


@asynccontextmanager
async def _hold_launch_lock() -> AsyncIterator[None]:
    # A new run has no queue task until it is queued. Abandoned runs are only failed under this
    # lock, so that a second launch cannot take such a run for abandoned.
    async with engine.begin() as connection:
        await connection.execute(select(func.pg_advisory_xact_lock(LAUNCH_LOCK)))
        yield


async def _queue_run(session: AsyncSession, run: ScrapeRun) -> None:
    try:
        await defer_scrape(run.id)
    except Exception:
        _mark_failed(run, "Could not queue the scrape run.")
        await session.commit()
        raise


async def _fail_abandoned_runs(session: AsyncSession) -> None:
    runs = await session.scalars(
        select(ScrapeRun).where(ScrapeRun.status.in_(ACTIVE_RUN_STATUSES)).with_for_update()
    )
    for run in runs:
        if not await has_unfinished_scrape(session, run.id):
            _mark_failed(run, "The run was abandoned with no waiting or running task.")
    await session.flush()


def _mark_failed(run: ScrapeRun, error: str) -> None:
    run.status = RunStatus.failed
    run.finished_at = utc_now()
    run.error = error


async def _require_run(session: AsyncSession, run_id: int) -> ScrapeRun:
    run = await session.get(ScrapeRun, run_id)
    if run is None:
        raise HTTPException(404, "Run not found")
    return run
