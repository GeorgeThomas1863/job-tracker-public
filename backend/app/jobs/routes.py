from typing import Annotated

from fastapi import APIRouter, Query

from app.auth.dependencies import CurrentUser
from app.db import DbSession
from app.jobs.queries import get_detail, list_jobs
from app.jobs.summary import get_summary
from app.jobs.tracking import patch_job
from app.schemas.common import Page, RecordId
from app.schemas.jobs import JobDetail, JobListItem, JobPatch, JobQuery, JobSummary

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("")
async def index(
    session: DbSession, user: CurrentUser, query: Annotated[JobQuery, Query()]
) -> Page[JobListItem]:
    return await list_jobs(session, user.id, query)


@router.get("/summary")
async def summary(session: DbSession, user: CurrentUser) -> JobSummary:
    return await get_summary(session, user.id)


@router.get("/{job_id}")
async def detail(job_id: RecordId, session: DbSession, user: CurrentUser) -> JobDetail:
    return await get_detail(session, user.id, job_id)


@router.patch("/{job_id}")
async def update(
    job_id: RecordId, body: JobPatch, session: DbSession, user: CurrentUser
) -> JobDetail:
    return await patch_job(session, user.id, job_id, body)
