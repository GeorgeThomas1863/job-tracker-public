import asyncio
import logging
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass
from functools import partial
from weakref import WeakValueDictionary

from sqlalchemy import select

from app.db import session_factory
from app.enums import DescriptionState
from app.limits import MAX_TITLE_READS_AT_ONCE, MAX_TITLE_READS_PER_BOARD
from app.models import Company, Job
from app.models.base import utc_now
from app.models.jobs import IS_OPEN
from app.places.place_jobs import place_job
from app.scrapers.base import BoardListing, Fetcher, JobGone, JobPosting
from app.scrapers.http import HttpClient
from app.scrapers.locations import infer_location, is_vague_location
from app.scrapers.registry import get_fetcher
from app.scrapers.store import board_of
from app.scrapers.text import optional_text, strip_nul

TITLE_READ_PAUSE = 0.2
# A site that fails this often in a row is blocking or broken, so the run leaves it alone.
MAX_READ_FAILURES_IN_A_ROW = 25
logger = logging.getLogger(__name__)
# One worker process runs, so a lock in memory is enough to fetch each description once.
_fetch_locks: WeakValueDictionary[int, asyncio.Lock] = WeakValueDictionary()


async def ensure_description(job_id: int, http: HttpClient) -> None:
    """Stores the missing description of an open job, or closes a job whose posting is gone."""
    lock = _fetch_locks.setdefault(job_id, asyncio.Lock())
    async with lock:
        wanted = await _find_wanted_posting(job_id)
        if wanted is None:
            return
        job, company, fetcher = wanted
        # No database connection is held here: the site can take minutes to answer.
        try:
            posting = await fetcher.fetch_posting(board_of(company), job.url, job.source_id, http)
        except JobGone:
            await _update_if_missing(job_id, _close_job)
            return
        await _update_if_missing(job_id, partial(_apply_posting, posting=posting))


@dataclass
class TitleReads:
    """One company's job pages still to be read in this run."""

    waiting: Iterator[int]
    failed: int = 0
    failed_in_a_row: int = 0


async def read_untitled_jobs(
    company: Company,
    listing: BoardListing,
    http: HttpClient,
    is_stopping: Callable[[], Awaitable[bool]],
) -> None:
    """Reads the pages of listed jobs that have no title yet, in the listing's order."""
    job_ids = await _find_untitled_jobs(company.id, listing)
    if not job_ids:
        return
    reads = TitleReads(iter(job_ids[:MAX_TITLE_READS_PER_BOARD]))
    async with asyncio.TaskGroup() as group:
        for _ in range(MAX_TITLE_READS_AT_ONCE):
            group.create_task(_read_in_turn(reads, http, is_stopping))
    still_waiting = await _find_untitled_jobs(company.id, listing)
    logger.info(
        "%s: %s jobs had no title, %s page reads failed, %s are still waiting",
        company.name,
        len(job_ids),
        reads.failed,
        len(still_waiting),
    )


async def _find_untitled_jobs(company_id: int, listing: BoardListing) -> list[int]:
    positions = {}
    for position, job in enumerate(listing.jobs):
        if not job.title:
            positions[job.source_id] = position
    if not positions:
        return []
    async with session_factory() as session:
        rows = await session.execute(
            select(Job.id, Job.source_id).where(
                Job.company_id == company_id,
                Job.title == "",
                Job.description_state != DescriptionState.fetched,
                IS_OPEN,
            )
        )
        listed = [row for row in rows if row.source_id in positions]
    listed.sort(key=lambda row: positions[row.source_id])
    return [row.id for row in listed]


async def _read_in_turn(
    reads: TitleReads, http: HttpClient, is_stopping: Callable[[], Awaitable[bool]]
) -> None:
    # The workers share one iterator, so each job is taken once.
    for job_id in reads.waiting:
        if reads.failed_in_a_row >= MAX_READ_FAILURES_IN_A_ROW or await is_stopping():
            return
        try:
            await ensure_description(job_id, http)
            reads.failed_in_a_row = 0
        except Exception:
            logger.exception("Could not read the page of job %s", job_id)
            reads.failed += 1
            reads.failed_in_a_row += 1
        await asyncio.sleep(TITLE_READ_PAUSE)


async def _find_wanted_posting(job_id: int) -> tuple[Job, Company, Fetcher] | None:
    async with session_factory() as session:
        job = await session.get(Job, job_id)
        if job is None:
            raise ValueError(f"Job {job_id} no longer exists")
        if not _needs_description(job):
            return None
        company = await session.get_one(Company, job.company_id)
    fetcher = get_fetcher(company.platform)
    if fetcher.description_in_listing:
        return None
    return job, company, fetcher


async def _update_if_missing(job_id: int, change: Callable[[Job], None]) -> None:
    async with session_factory() as session:
        job = await session.get(Job, job_id, with_for_update=True)
        if job is not None and _needs_description(job):
            change(job)
            await place_job(session, job_id)
            await session.commit()


def _needs_description(job: Job) -> bool:
    is_missing = job.description is None and job.description_state != DescriptionState.fetched
    return job.closed_at is None and is_missing


def _close_job(job: Job) -> None:
    job.closed_at = utc_now()
    # A dead link can stay listed and reopen the job. Its page still counts as read.
    if not job.title:
        job.description_state = DescriptionState.fetched


def _apply_posting(job: Job, posting: JobPosting) -> None:
    job.description = optional_text(posting.description)
    job.description_state = DescriptionState.fetched
    job.posted_at = posting.posted_at or job.posted_at
    job.salary = job.salary or strip_nul(posting.salary)
    _replace_title(job, strip_nul(posting.title))
    _fill_place(job, strip_nul(posting.location))


def _replace_title(job: Job, title: str | None) -> None:
    """A title the listing named stays. A guessed or missing one gives way to the posting's."""
    if title and (job.is_title_guessed or not job.title):
        job.title = title
        job.is_title_guessed = False


def _fill_place(job: Job, location: str | None) -> None:
    if not location:
        return
    countries, is_remote = infer_location(location)
    if is_vague_location(job.location):
        job.location = location
    job.country_codes = job.country_codes or countries
    job.is_remote = is_remote if job.is_remote is None else job.is_remote
