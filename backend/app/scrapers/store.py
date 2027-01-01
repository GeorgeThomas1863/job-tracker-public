import logging

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.dialects.postgresql import Insert, insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.base import ColumnCollection
from sqlalchemy.sql.elements import ColumnElement

from app.enums import DescriptionState
from app.models import Company, Job, JobPlace
from app.models.base import utc_now
from app.models.jobs import IS_OPEN, US_COUNTRY_CODES
from app.places.place_jobs import place_company_jobs
from app.scrapers.base import Board, BoardListing, ListedJob
from app.scrapers.locations import VAGUE_LOCATION, infer_location
from app.scrapers.text import is_safe_url, optional_text, strip_nul

BATCH_SIZE = 500
logger = logging.getLogger(__name__)


async def save_listing(session: AsyncSession, company_id: int, listing: BoardListing) -> int:
    rows = _build_rows(company_id, listing.jobs)
    new_jobs = 0
    for start in range(0, len(rows), BATCH_SIZE):
        batch = rows[start : start + BATCH_SIZE]
        stored_ids = await _find_stored_ids(session, company_id, batch)
        wanted = _drop_new_jobs_abroad(company_id, batch, stored_ids)
        if wanted:
            await session.execute(_build_upsert(wanted))
        new_jobs += len(wanted) - len(stored_ids)
    await place_company_jobs(session, company_id)
    unknown = await session.scalar(
        select(func.count())
        .select_from(Job)
        .where(
            Job.company_id == company_id,
            IS_OPEN,
            Job.location.is_not(None),
            Job.location != "",
            Job.is_remote.is_not(True),
            ~select(JobPlace.job_id).where(JobPlace.job_id == Job.id).exists(),
        )
    )
    if unknown:
        logger.info("Company %s: %s open jobs had no known town", company_id, unknown)
    return new_jobs


def board_of(company: Company) -> Board:
    return Board(company.platform, company.board_id, company.host)


def _build_rows(company_id: int, jobs: list[ListedJob]) -> list[dict]:
    rows = {}
    for job in jobs:
        if not is_safe_url(job.url):
            logger.warning(
                "SKIPPED JOB %s of company %s: the link is not http or https",
                job.source_id,
                company_id,
            )
            continue
        rows[job.source_id] = _build_row(company_id, job)
    return list(rows.values())


def _build_row(company_id: int, job: ListedJob) -> dict:
    location = strip_nul(job.location)
    countries, is_remote = infer_location(location)
    description = optional_text(job.description)
    now = utc_now()
    return {
        "company_id": company_id,
        "source_id": job.source_id,
        "url": job.url,
        "title": strip_nul(job.title),
        "is_title_guessed": job.is_title_guessed,
        "department": strip_nul(job.department),
        "location": location,
        "country_codes": job.country_codes or countries,
        "is_remote": is_remote if job.is_remote is None else job.is_remote,
        "salary": strip_nul(job.salary),
        "description": description,
        "description_state": (
            DescriptionState.fetched if description else DescriptionState.pending
        ),
        "posted_at": job.posted_at,
        "first_seen_at": now,
        "last_seen_at": now,
        "missed_listings": 0,
        "closed_at": None,
    }


async def _find_stored_ids(session: AsyncSession, company_id: int, batch: list[dict]) -> set[str]:
    source_ids = [row["source_id"] for row in batch]
    stored = await session.scalars(
        select(Job.source_id).where(Job.company_id == company_id, Job.source_id.in_(source_ids))
    )
    return set(stored)


def _drop_new_jobs_abroad(company_id: int, batch: list[dict], stored_ids: set[str]) -> list[dict]:
    """Stored jobs stay in the batch, so one that moves abroad gets its new location."""
    wanted = []
    for row in batch:
        if row["source_id"] in stored_ids or _is_us_or_remote(row):
            wanted.append(row)
    if len(wanted) < len(batch):
        logger.info(
            "SKIPPED %s jobs of company %s: outside the US and not remote",
            len(batch) - len(wanted),
            company_id,
        )
    return wanted


def _is_us_or_remote(row: dict) -> bool:
    """The same rule as IS_US_OR_REMOTE, for a job that is not stored yet."""
    countries = row["country_codes"]
    is_us = not set(US_COUNTRY_CODES).isdisjoint(countries)
    return is_us or not countries or row["is_remote"] is True


def _build_upsert(batch: list[dict]) -> Insert:
    statement = insert(Job).values(batch)
    listed = statement.excluded
    replaced = ("url", "department", "last_seen_at", "missed_listings", "closed_at")
    changes = {column: listed[column] for column in replaced}
    changes |= _build_title_changes(listed)
    changes |= _build_place_changes(listed)
    changes["salary"] = func.coalesce(listed.salary, Job.salary)
    changes["description"] = func.coalesce(listed.description, Job.description)
    changes["description_state"] = case(
        (listed.description.is_not(None), listed.description_state),
        else_=Job.description_state,
    )
    # The first date wins: relative dates such as "30+ Days Ago" move forward every day.
    changes["posted_at"] = func.coalesce(Job.posted_at, listed.posted_at)
    return statement.on_conflict_do_update(
        index_elements=[Job.company_id, Job.source_id], set_=changes
    )


def _build_title_changes(listed: ColumnCollection) -> dict[str, ColumnElement]:
    """Keeps a title read from the posting when the listing only guesses one or has none."""
    is_guess_over_title = and_(listed.is_title_guessed, Job.title != "", ~Job.is_title_guessed)
    keeps_title = or_(listed.title == "", is_guess_over_title)
    return {
        "title": case((keeps_title, Job.title), else_=listed.title),
        "is_title_guessed": case(
            (keeps_title, Job.is_title_guessed), else_=listed.is_title_guessed
        ),
    }


def _build_place_changes(listed: ColumnCollection) -> dict[str, ColumnElement]:
    """Keeps what the posting's own page filled in while the listing says nothing new."""
    is_vague = or_(
        listed.location.is_(None),
        listed.location == "",
        listed.location.regexp_match(VAGUE_LOCATION, "i"),
    )
    is_unchanged = or_(is_vague, listed.location.is_not_distinct_from(Job.location))
    keeps_countries = and_(is_unchanged, func.cardinality(listed.country_codes) == 0)
    return {
        "location": case(
            (is_vague, func.coalesce(Job.location, listed.location)), else_=listed.location
        ),
        "country_codes": case((keeps_countries, Job.country_codes), else_=listed.country_codes),
        "is_remote": case(
            (is_unchanged, func.coalesce(listed.is_remote, Job.is_remote)), else_=listed.is_remote
        ),
    }
