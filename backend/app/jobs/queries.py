from datetime import timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Numeric, Select, case, cast, func, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.enums import ACTIVE_STATUSES, JobStatus
from app.models.base import utc_now
from app.models.companies import Company
from app.models.jobs import IS_OPEN, IS_US_OR_REMOTE, POSTING_DATE, Job
from app.models.matching import NOT_HIDDEN, UserJob
from app.models.profile import Profile
from app.pages import fetch_page
from app.places.area import SearchArea, find_search_area, is_in_area, nearest_miles
from app.presets.companies import find_limiting_preset, listed_companies
from app.schemas.common import Page
from app.schemas.jobs import JobDetail, JobListItem, JobQuery

AMOUNT = r"[0-9][0-9,]*(?:\.[0-9]+)?"
# In "90 - 120k" the suffix after the range also belongs to the first amount.
RANGE_END = rf"(?:\s*(?:-|–|—|to)\s*[^0-9a-z]*{AMOUNT})?"
AMOUNT_SUFFIX = rf"^[^0-9]*{AMOUNT}{RANGE_END}\s*([km])(?![a-z])"


def salary_amount(salary: ColumnElement) -> ColumnElement:
    amount = cast(func.replace(func.substring(salary, f"({AMOUNT})"), ",", ""), Numeric)
    suffix = func.substring(func.lower(salary), AMOUNT_SUFFIX)
    return amount * case((suffix == "k", 1_000), (suffix == "m", 1_000_000), else_=1)


SORT_COLUMNS = {
    "score": UserJob.score,
    "title": func.lower(Job.title),
    "company": func.lower(Company.name),
    "location": func.lower(Job.location),
    "salary": salary_amount(Job.salary),
    "posted": Job.posted_at,
    "status": case({status: stage for stage, status in enumerate(JobStatus)}, value=UserJob.status),
}


async def list_jobs(session: AsyncSession, user_id: UUID, query: JobQuery) -> Page[JobListItem]:
    # Looked up first: one query that also handles "no list" cannot use the index on jobs.
    preset_id = await find_limiting_preset(session, user_id)
    area = await _find_user_area(session, user_id)
    filtered = build_filtered_query(user_id, query, preset_id, area)
    rows, total = await fetch_page(session, filtered, query.page, *build_sort(query))
    items = []
    for row in rows:
        items.append(build_list_item(*row))
    return Page(items=items, total=total, page=query.page)


async def get_detail(session: AsyncSession, user_id: UUID, job_id: int) -> JobDetail:
    area = await _find_user_area(session, user_id)
    result = await session.execute(select_user_jobs(user_id, area).where(UserJob.job_id == job_id))
    row = result.one_or_none()
    if row is None:
        raise job_not_found(job_id)
    return build_detail(*row)


def job_not_found(job_id: int) -> HTTPException:
    return HTTPException(404, f"Job {job_id} not found")


async def _find_user_area(session: AsyncSession, user_id: UUID) -> SearchArea | None:
    profile = await session.get(Profile, user_id)
    return await find_search_area(session, profile) if profile is not None else None


def build_filtered_query(
    user_id: UUID, query: JobQuery, preset_id: int | None, area: SearchArea | None
) -> Select:
    conditions = visibility_conditions(query, preset_id)
    if area is not None:
        conditions.append(or_(is_in_area(area), UserJob.status.is_not(None)))
    return select_user_jobs(user_id, area).where(*conditions, *filter_conditions(query))


def select_user_jobs(user_id: UUID, area: SearchArea | None) -> Select:
    distance = nearest_miles(area) if area is not None else literal(None)
    return (
        select(Job, UserJob, Company.name, distance.label("distance_miles"))
        .select_from(UserJob)
        .join(Job, Job.id == UserJob.job_id)
        .join(Company, Company.id == Job.company_id)
        .where(UserJob.user_id == user_id)
    )


def visibility_conditions(query: JobQuery, preset_id: int | None) -> list[ColumnElement]:
    is_tracked = UserJob.status.is_not(None)
    conditions = [
        UserJob.hidden_at.is_not(None) if query.show_hidden else NOT_HIDDEN,
        or_(UserJob.score >= query.min_score, is_tracked),
        or_(IS_US_OR_REMOTE, is_tracked),
    ]
    if preset_id is not None:
        # Company.id, because the same test on Job.company_id makes the database read every job.
        conditions.append(or_(Company.id.in_(listed_companies(preset_id)), is_tracked))
    if not query.show_closed:
        conditions.append(or_(IS_OPEN, is_tracked))
    return conditions


def filter_conditions(query: JobQuery) -> list[ColumnElement]:
    conditions = []
    if query.status is not None:
        conditions.append(UserJob.status == query.status)
    if query.active_only:
        conditions.append(UserJob.status.in_(ACTIVE_STATUSES))
    if query.remote_only:
        conditions.append(Job.is_remote.is_(True))
    if query.posted_within_days is not None:
        oldest = utc_now() - timedelta(days=query.posted_within_days)
        conditions.append(POSTING_DATE >= oldest)
    if query.search:
        conditions.append(
            or_(
                Job.title.icontains(query.search, autoescape=True),
                Company.name.icontains(query.search, autoescape=True),
            )
        )
    return conditions


def build_sort(query: JobQuery) -> tuple[ColumnElement, ColumnElement]:
    column = SORT_COLUMNS[query.sort]
    ordered = column.asc() if query.direction == "asc" else column.desc()
    return ordered.nulls_last(), Job.id.asc()


def build_detail(
    job: Job, match: UserJob, company_name: str, distance_miles: float | None
) -> JobDetail:
    return JobDetail(
        **build_list_item(job, match, company_name, distance_miles).model_dump(),
        url=job.url,
        department=job.department,
        description=job.description,
        summary=match.summary,
        category_points=match.category_points,
        green_flags=match.green_flags,
        red_flags=match.red_flags,
        quick_score=match.quick_score,
        quick_reason=match.quick_reason,
        graded_at=match.graded_at,
        applied_on=match.applied_on,
        notes=match.notes,
    )


def build_list_item(
    job: Job, match: UserJob, company_name: str, distance_miles: float | None
) -> JobListItem:
    return JobListItem(
        id=job.id,
        title=job.title,
        company_name=company_name,
        location=job.location,
        distance_miles=round(distance_miles) if distance_miles is not None else None,
        is_remote=job.is_remote,
        salary=job.salary,
        posted_at=job.posted_at,
        first_seen_at=job.first_seen_at,
        score=match.score,
        status=match.status,
        is_closed=job.closed_at is not None,
        is_hidden=match.hidden_at is not None,
    )
