from datetime import timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Numeric, Select, case, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.enums import ACTIVE_STATUSES, JobStatus
from app.models.base import utc_now
from app.models.companies import Company
from app.models.jobs import IS_OPEN, IS_US_OR_REMOTE, POSTING_DATE, Job
from app.models.matching import NOT_HIDDEN, UserJob
from app.pages import fetch_page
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
    filtered = build_filtered_query(user_id, query)
    rows, total = await fetch_page(session, filtered, query.page, *build_sort(query))
    items = [build_list_item(job, match, company_name) for job, match, company_name in rows]
    return Page(items=items, total=total, page=query.page)


async def get_detail(session: AsyncSession, user_id: UUID, job_id: int) -> JobDetail:
    result = await session.execute(select_user_jobs(user_id).where(UserJob.job_id == job_id))
    row = result.one_or_none()
    if row is None:
        raise job_not_found(job_id)
    return build_detail(*row)


def job_not_found(job_id: int) -> HTTPException:
    return HTTPException(404, f"Job {job_id} not found")


def build_filtered_query(user_id: UUID, query: JobQuery) -> Select:
    return select_user_jobs(user_id).where(*visibility_conditions(query), *filter_conditions(query))


def select_user_jobs(user_id: UUID) -> Select:
    return (
        select(Job, UserJob, Company.name)
        .select_from(UserJob)
        .join(Job, Job.id == UserJob.job_id)
        .join(Company, Company.id == Job.company_id)
        .where(UserJob.user_id == user_id)
    )


def visibility_conditions(query: JobQuery) -> list[ColumnElement]:
    is_tracked = UserJob.status.is_not(None)
    conditions = [
        UserJob.hidden_at.is_not(None) if query.show_hidden else NOT_HIDDEN,
        or_(UserJob.score >= query.min_score, is_tracked),
        or_(IS_US_OR_REMOTE, is_tracked),
    ]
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


def build_detail(job: Job, match: UserJob, company_name: str) -> JobDetail:
    return JobDetail(
        **build_list_item(job, match, company_name).model_dump(),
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


def build_list_item(job: Job, match: UserJob, company_name: str) -> JobListItem:
    return JobListItem(
        id=job.id,
        title=job.title,
        company_name=company_name,
        location=job.location,
        is_remote=job.is_remote,
        salary=job.salary,
        posted_at=job.posted_at,
        first_seen_at=job.first_seen_at,
        score=match.score,
        status=match.status,
        is_closed=job.closed_at is not None,
        is_hidden=match.hidden_at is not None,
    )
