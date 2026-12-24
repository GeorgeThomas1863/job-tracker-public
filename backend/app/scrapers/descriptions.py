import asyncio
from collections.abc import Callable
from functools import partial
from weakref import WeakValueDictionary

from app.db import session_factory
from app.enums import DescriptionState
from app.models import Company, Job
from app.models.base import utc_now
from app.scrapers.base import Fetcher, JobGone, JobPosting
from app.scrapers.http import HttpClient
from app.scrapers.locations import infer_location
from app.scrapers.registry import get_fetcher
from app.scrapers.store import board_of, is_vague_location
from app.scrapers.text import optional_text, strip_nul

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
            await session.commit()


def _needs_description(job: Job) -> bool:
    is_missing = job.description is None and job.description_state != DescriptionState.fetched
    return job.closed_at is None and is_missing


def _close_job(job: Job) -> None:
    job.closed_at = utc_now()


def _apply_posting(job: Job, posting: JobPosting) -> None:
    job.description = optional_text(posting.description)
    job.description_state = DescriptionState.fetched
    job.posted_at = posting.posted_at or job.posted_at
    _fill_place(job, strip_nul(posting.location))


def _fill_place(job: Job, location: str | None) -> None:
    if not location:
        return
    countries, is_remote = infer_location(location)
    if is_vague_location(job.location):
        job.location = location
    job.country_codes = job.country_codes or countries
    job.is_remote = is_remote if job.is_remote is None else job.is_remote
