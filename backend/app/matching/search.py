import re
from datetime import timedelta

from sqlalchemy import Integer, and_, false, func, literal, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.enums import MatchState
from app.matching.records import queued_values
from app.models.base import utc_now
from app.models.companies import Company
from app.models.jobs import IS_OPEN, IS_US_OR_REMOTE, POSTING_DATE, Job
from app.models.matching import UserJob
from app.models.profile import Profile
from app.places.area import find_search_area, is_in_area
from app.presets.companies import covers_company

LIKE_SPECIALS = re.compile(r"([\\%_])")


async def queue_new_matches(session: AsyncSession, profile: Profile) -> None:
    conditions = await _search_conditions_in_area(session, profile)
    found = (
        select(literal(profile.user_id), Job.id, literal(profile.version, Integer))
        .join(Company, Company.id == Job.company_id)
        .where(*conditions)
    )
    statement = insert(UserJob).from_select(
        ["user_id", "job_id", "profile_version"], found, include_defaults=False
    )
    await session.execute(
        statement.on_conflict_do_update(
            index_elements=[UserJob.user_id, UserJob.job_id],
            set_={**queued_values(statement.excluded.profile_version), "updated_at": func.now()},
            where=or_(
                UserJob.match_state == MatchState.failed,
                and_(
                    UserJob.match_state == MatchState.rejected,
                    UserJob.quick_score.is_(None),
                ),
            ),
        )
    )


async def passes_search(session: AsyncSession, profile: Profile, job_id: int) -> bool:
    conditions = await _search_conditions_in_area(session, profile)
    found = await session.scalar(
        select(Job.id)
        .join(Company, Company.id == Job.company_id)
        .where(Job.id == job_id, *conditions)
    )
    return found is not None


async def _search_conditions_in_area(
    session: AsyncSession, profile: Profile
) -> list[ColumnElement]:
    conditions = _search_conditions(profile)
    area = await find_search_area(session, profile)
    if area is not None:
        conditions.append(is_in_area(area))
    return conditions


def _search_conditions(profile: Profile) -> list[ColumnElement]:
    oldest = utc_now() - timedelta(days=profile.max_posting_age_days)
    conditions = [
        IS_OPEN,
        IS_US_OR_REMOTE,
        _title_condition([*profile.target_titles, *profile.title_keywords]),
        POSTING_DATE >= oldest,
        covers_company(profile.preset_id, Company.id),
    ]
    if profile.excluded_title_words:
        conditions.append(~_whole_word_condition(profile.excluded_title_words))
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
