import asyncio
import logging
from functools import partial
from time import monotonic

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import session_factory
from app.enums import ACTIVE_RUN_STATUSES, BoardStatus, Platform, RunStatus
from app.failures import describe_failure
from app.limits import MAX_BOARDS_AT_ONCE
from app.models import Company, Profile, ScrapeRun, ScrapeRunBoard, User
from app.models.base import utc_now
from app.models.profile import MATCHABLE_USER
from app.presets.companies import covers_company, has_company_list
from app.queue import defer_match
from app.scrapers.base import BoardListing
from app.scrapers.closing import close_missing_jobs, is_complete_listing
from app.scrapers.descriptions import read_untitled_jobs
from app.scrapers.http import HttpClient
from app.scrapers.registry import get_fetcher
from app.scrapers.store import board_of, save_listing

DEFAULT_PLATFORM_LIMIT = 4
PLATFORM_LIMITS = {
    Platform.workday: 10,
    Platform.greenhouse: 6,
    Platform.ashby: 6,
    Platform.oracle: 6,
    Platform.lever: 6,
    Platform.workable: 6,
    Platform.smartrecruiters: 6,
    # These share one firewall, which blocks fast requests.
    Platform.legacyicims: 2,
    # Every company here shares one rate limit.
    Platform.eightfold: 1,
}
logger = logging.getLogger(__name__)


async def run_scrape(run_id: int) -> None:
    if not await _mark_run_started(run_id):
        return
    failures = []
    # Matching still runs for the boards that finished when the scraping step fails.
    for step in (_scrape_remaining_boards, _queue_matching):
        try:
            await step(run_id)
        except Exception as error:
            logger.exception("Scrape run %s failed", run_id)
            failures.append(describe_failure("Scrape run", error))
    await _record_final_status(run_id, " ".join(failures) or None)


async def _mark_run_started(run_id: int) -> bool:
    async with session_factory() as session:
        run = await session.get(ScrapeRun, run_id, with_for_update=True)
        if run is None:
            raise ValueError(f"Scrape run {run_id} does not exist")
        if run.status not in ACTIVE_RUN_STATUSES:
            logger.info("Skipped scrape run %s because it is already %s", run_id, run.status)
            return False
        run.started_at = run.started_at or utc_now()
        if run.status == RunStatus.queued:
            run.status = RunStatus.running
        await session.commit()
        return True


async def _scrape_remaining_boards(run_id: int) -> None:
    companies = await _plan_boards(run_id)
    board_slots = asyncio.Semaphore(MAX_BOARDS_AT_ONCE)
    platform_slots = {
        platform: asyncio.Semaphore(PLATFORM_LIMITS.get(platform, DEFAULT_PLATFORM_LIMIT))
        for platform in Platform
    }
    async with HttpClient() as http:
        scrapes = [
            _scrape_when_free(run_id, company, http, platform_slots[company.platform], board_slots)
            for company in companies
        ]
        outcomes = await asyncio.gather(*scrapes, return_exceptions=True)
    _raise_unrecorded_boards(companies, outcomes)


async def _plan_boards(run_id: int) -> list[Company]:
    async with session_factory() as session:
        run = await session.get(ScrapeRun, run_id)
        # Without a list the preset covers every company, and the run history must say so.
        if not await has_company_list(session, run.preset_id):
            run.preset_id = None
        finished = select(ScrapeRunBoard.company_id).where(ScrapeRunBoard.run_id == run_id)
        companies = list(
            await session.scalars(
                select(Company)
                .where(
                    Company.is_active.is_(True),
                    Company.id.not_in(finished),
                    covers_company(run.preset_id, Company.id),
                )
                .order_by(Company.id)
            )
        )
        run.boards_total = run.boards_done + len(companies)
        await session.commit()
        return companies


async def _scrape_when_free(
    run_id: int,
    company: Company,
    http: HttpClient,
    platform_slot: asyncio.Semaphore,
    board_slot: asyncio.Semaphore,
) -> None:
    # The platform slot comes first, so a board waiting on a busy platform holds no shared slot.
    async with platform_slot, board_slot:
        if not await _is_stopping(run_id):
            await _scrape_board(run_id, company, http)


async def _is_stopping(run_id: int) -> bool:
    async with session_factory() as session:
        status = await session.scalar(select(ScrapeRun.status).where(ScrapeRun.id == run_id))
        return status == RunStatus.stopping


async def _scrape_board(run_id: int, company: Company, http: HttpClient) -> None:
    started = monotonic()
    try:
        listing = await get_fetcher(company.platform).list_jobs(board_of(company), http)
        await _store_listing(run_id, company.id, listing, started)
    except Exception as error:
        logger.exception("Board %s failed", company.name)
        await _store_failure(run_id, company, error, started)
        return
    await _read_titles(run_id, company, listing, http)


async def _read_titles(
    run_id: int, company: Company, listing: BoardListing, http: HttpClient
) -> None:
    # The board's result is already stored, so a failure here is only logged.
    try:
        await read_untitled_jobs(company, listing, http, partial(_is_stopping, run_id))
    except Exception:
        logger.exception("Reading job pages of %s failed", company.name)


async def _store_listing(
    run_id: int, company_id: int, listing: BoardListing, started: float
) -> None:
    async with session_factory() as session:
        jobs_new = await save_listing(session, company_id, listing)
        result = ScrapeRunBoard(
            run_id=run_id,
            company_id=company_id,
            status=(
                BoardStatus.succeeded if is_complete_listing(listing) else BoardStatus.incomplete
            ),
            jobs_found=len(listing.jobs),
            jobs_new=jobs_new,
            jobs_closed=await close_missing_jobs(session, company_id, listing),
        )
        await _commit_result(session, result, started)


async def _store_failure(run_id: int, company: Company, error: Exception, started: float) -> None:
    async with session_factory() as session:
        result = ScrapeRunBoard(
            run_id=run_id,
            company_id=company.id,
            status=BoardStatus.failed,
            jobs_found=0,
            jobs_new=0,
            jobs_closed=0,
            error=describe_failure(company.name, error),
        )
        await _commit_result(session, result, started)


async def _commit_result(session: AsyncSession, result: ScrapeRunBoard, started: float) -> None:
    result.duration_ms = int((monotonic() - started) * 1000)
    result.finished_at = utc_now()
    session.add(result)
    await session.execute(
        update(ScrapeRun)
        .where(ScrapeRun.id == result.run_id)
        .values(
            boards_done=ScrapeRun.boards_done + 1,
            boards_failed=ScrapeRun.boards_failed + int(result.status == BoardStatus.failed),
            jobs_found=ScrapeRun.jobs_found + result.jobs_found,
            jobs_new=ScrapeRun.jobs_new + result.jobs_new,
            jobs_closed=ScrapeRun.jobs_closed + result.jobs_closed,
        )
    )
    await session.commit()


def _raise_unrecorded_boards(
    companies: list[Company], outcomes: list[BaseException | None]
) -> None:
    unrecorded = []
    for company, outcome in zip(companies, outcomes, strict=True):
        if outcome is not None:
            logger.error("No result stored for board %s", company.name, exc_info=outcome)
            unrecorded.append(company.name)
    if unrecorded:
        raise RuntimeError(f"No result could be stored for {len(unrecorded)} boards")


async def _queue_matching(run_id: int) -> None:
    async with session_factory() as session:
        run = await session.get(ScrapeRun, run_id)
        if not run.boards_done:
            return
        user_ids = await session.scalars(select(User.id).join(Profile).where(*MATCHABLE_USER))
        for user_id in user_ids:
            await defer_match(user_id)


async def _record_final_status(run_id: int, error: str | None) -> None:
    async with session_factory() as session:
        run = await session.get(ScrapeRun, run_id, with_for_update=True)
        if run.status not in ACTIVE_RUN_STATUSES:
            return
        if error:
            run.status = RunStatus.failed
        elif run.status == RunStatus.stopping:
            run.status = RunStatus.stopped
        else:
            run.status = RunStatus.finished
        run.error = error
        run.finished_at = utc_now()
        await session.commit()
