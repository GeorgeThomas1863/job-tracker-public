import asyncio
import logging
from collections.abc import Iterator
from uuid import UUID

from app.ai.client import DailyLimitReached
from app.db import session_factory
from app.failures import describe_failure
from app.limits import MAX_JOBS_AT_ONCE
from app.matching.grade import grade_job
from app.matching.quick_check import quick_check
from app.matching.records import (
    QueuedMatch,
    failed_values,
    find_matchable_profile,
    find_queued_match,
    graded_values,
    is_job_closed,
    kept_grade_values,
    queued_job_ids,
    rejected_values,
    save_result,
)
from app.matching.scoring import QUICK_PASS_SCORE
from app.matching.search import passes_search, queue_new_matches
from app.models.jobs import Job
from app.scrapers.descriptions import ensure_description
from app.scrapers.http import HttpClient

CLOSED_ERROR = "The job closed before it could be graded."
logger = logging.getLogger(__name__)


async def match_user(user_id: UUID) -> None:
    job_ids = await _queue_matches(user_id)
    await _match_all(user_id, job_ids)


async def _queue_matches(user_id: UUID) -> list[int]:
    async with session_factory() as session:
        profile = await find_matchable_profile(session, user_id)
        if profile is None:
            logger.info(
                "Skipped matching for user %s: not verified, disabled or no confirmed profile",
                user_id,
            )
            return []
        await queue_new_matches(session, profile)
        await session.commit()
        return await queued_job_ids(session, user_id)


async def _match_all(user_id: UUID, job_ids: list[int]) -> None:
    waiting = iter(job_ids)
    limit_reached = asyncio.Event()
    async with HttpClient() as http, asyncio.TaskGroup() as group:
        for _ in range(MAX_JOBS_AT_ONCE):
            group.create_task(_match_in_turn(user_id, waiting, http, limit_reached))


async def _match_in_turn(
    user_id: UUID, waiting: Iterator[int], http: HttpClient, limit_reached: asyncio.Event
) -> None:
    # The workers share one iterator, so each job is taken once.
    for job_id in waiting:
        if limit_reached.is_set():
            return
        try:
            await _match_job(user_id, job_id, http)
        except DailyLimitReached:
            logger.info("Daily AI limit reached for user %s. Jobs stay queued", user_id)
            limit_reached.set()


async def _match_job(user_id: UUID, job_id: int, http: HttpClient) -> None:
    match = await find_queued_match(user_id, job_id)
    if match is None:
        return
    try:
        values = await _decide(match, http)
    except DailyLimitReached:
        raise
    except Exception as error:
        logger.exception("Matching job %s for user %s failed", job_id, user_id)
        values = failed_values(describe_failure("Grading this job", error))
    await save_result(match, values)


async def _decide(match: QueuedMatch, http: HttpClient) -> dict[str, object]:
    job = await _fetch_if_wanted(match, http)
    if job is None:
        return await _unwanted_values(match)
    user_id = match.profile.user_id
    quick = await quick_check(user_id, match.profile, job, match.company_name)
    if quick.score < QUICK_PASS_SCORE:
        return rejected_values(quick)
    grade = await grade_job(user_id, job.id, match.profile, job, match.company_name)
    return graded_values(quick, grade)


async def _fetch_if_wanted(match: QueuedMatch, http: HttpClient) -> Job | None:
    """The job with its description, or None when it is closed or no longer passes the search."""
    if await _read_wanted_job(match) is None:
        return None
    await ensure_description(match.job_id, http)
    # The posting's own date and location can take the job out of the search.
    job = await _read_wanted_job(match)
    if job is not None and not job.description:
        raise ValueError("The job has no description")
    return job


async def _read_wanted_job(match: QueuedMatch) -> Job | None:
    async with session_factory() as session:
        if not await passes_search(session, match.profile, match.job_id):
            return None
        return await session.get_one(Job, match.job_id)


async def _unwanted_values(match: QueuedMatch) -> dict[str, object]:
    if match.is_graded:
        return kept_grade_values()
    # Failed matches are queued again if the job reopens. Rejected ones never are.
    if await is_job_closed(match.job_id):
        return failed_values(CLOSED_ERROR)
    return rejected_values()
