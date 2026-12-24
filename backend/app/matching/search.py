import re
from datetime import timedelta

from sqlalchemy import Integer, false, func, literal, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.enums import MatchState
from app.matching.records import queued_values
from app.models.base import utc_now
from app.models.companies import Company
from app.models.jobs import IS_OPEN, POSTING_DATE, Job
from app.models.matching import UserJob
from app.models.profile import Profile

LIKE_SPECIALS = re.compile(r"([\\%_])")


async def queue_new_matches(session: AsyncSession, profile: Profile) -> None:
    found = (
        select(literal(profile.user_id), Job.id, literal(profile.version, Integer))
        .join(Company, Company.id == Job.company_id)
        .where(*_search_conditions(profile))
    )
    statement = insert(UserJob).from_select(
        ["user_id", "job_id", "profile_version"], found, include_defaults=False
    )
    await session.execute(
        statement.on_conflict_do_update(
            index_elements=[UserJob.user_id, UserJob.job_id],
            set_={**queued_values(statement.excluded.profile_version), "updated_at": func.now()},
            where=UserJob.match_state == MatchState.failed,
        )
    )


async def passes_search(session: AsyncSession, profile: Profile, job_id: int) -> bool:
    found = await session.scalar(
        select(Job.id)
        .join(Company, Company.id == Job.company_id)
        .where(Job.id == job_id, *_search_conditions(profile))
    )
    return found is not None


def _search_conditions(profile: Profile) -> list[ColumnElement]:
    oldest = utc_now() - timedelta(days=profile.max_posting_age_days)
    conditions = [
        IS_OPEN,
        _title_condition([*profile.target_titles, *profile.title_keywords]),
        POSTING_DATE >= oldest,
    ]
    if profile.excluded_title_words:
        conditions.append(~_whole_word_condition(profile.excluded_title_words))
    if profile.countries:
        conditions.append(_country_condition(profile.countries))
    if profile.remote_only:
        conditions.append(or_(Job.is_remote.is_(True), Job.is_remote.is_(None)))
    if profile.avoided_companies:
        avoided = [name.strip().lower() for name in profile.avoided_companies]
        conditions.append(func.lower(Company.name).not_in(avoided))
    return conditions


def _title_condition(terms: list[str]) -> ColumnElement:
    matches = []
    for term in terms:
        # ILIKE on the bare column, so the trigram indexes can serve it.
        literal_term = LIKE_SPECIALS.sub(r"\\\1", term)
        pattern = f"%{literal_term}%"
        matches.append(Job.title.ilike(pattern, escape="\\"))
        matches.append(Job.department.ilike(pattern, escape="\\"))
    return or_(false(), *matches)


def _whole_word_condition(words: list[str]) -> ColumnElement:
    alternatives = "|".join(re.escape(word) for word in words)
    # Lookarounds rather than \y, which fails beside words such as "C++" or ".NET".
    return Job.title.regexp_match(rf"(?<!\w)(?:{alternatives})(?!\w)", flags="i")


def _country_condition(countries: list[str]) -> ColumnElement:
    return or_(
        Job.country_codes.overlap(countries),
        func.cardinality(Job.country_codes) == 0,
        Job.is_remote.is_(True),
    )
