from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import JobStatus
from app.jobs.queries import get_detail, job_not_found
from app.models.base import utc_now
from app.models.matching import UserJob
from app.schemas.jobs import JobDetail, JobPatch


async def patch_job(
    session: AsyncSession, user_id: UUID, job_id: int, patch: JobPatch
) -> JobDetail:
    match = await lock_match(session, user_id, job_id)
    apply_tracking_changes(match, patch)
    await session.commit()
    return await get_detail(session, user_id, job_id)


async def lock_match(session: AsyncSession, user_id: UUID, job_id: int) -> UserJob:
    match = await session.scalar(
        select(UserJob)
        .where(UserJob.user_id == user_id, UserJob.job_id == job_id)
        .with_for_update()
    )
    if match is None:
        raise job_not_found(job_id)
    return match


def apply_tracking_changes(match: UserJob, patch: JobPatch) -> None:
    changes = patch.model_dump(exclude_unset=True, exclude={"local_date"})
    if "is_hidden" in changes:
        set_hidden(match, changes.pop("is_hidden"))
    for name, value in changes.items():
        setattr(match, name, value)
    if changes.get("status") == JobStatus.applied and "applied_on" not in changes:
        match.applied_on = match.applied_on or patch.local_date or utc_now().date()


def set_hidden(match: UserJob, is_hidden: bool) -> None:
    match.hidden_at = (match.hidden_at or utc_now()) if is_hidden else None
