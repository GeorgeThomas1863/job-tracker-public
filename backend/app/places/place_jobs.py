from collections.abc import Sequence

from sqlalchemy import Row, delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models import Job, JobPlace
from app.places.find import find_positions

BATCH_SIZE = 500


async def place_company_jobs(session: AsyncSession, company_id: int) -> None:
    await _place_jobs(session, Job.company_id == company_id)


async def place_job(session: AsyncSession, job_id: int) -> None:
    await _place_jobs(session, Job.id == job_id)


async def _place_jobs(session: AsyncSession, wanted: ColumnElement) -> None:
    await session.flush()
    last_id = 0
    while True:
        jobs = (
            await session.execute(
                select(Job.id, Job.location)
                .where(
                    wanted,
                    Job.id > last_id,
                    Job.placed_location.is_distinct_from(Job.location),
                )
                .order_by(Job.id)
                .limit(BATCH_SIZE)
                .with_for_update()
            )
        ).all()
        if not jobs:
            return
        await _replace_places(session, jobs)
        last_id = jobs[-1].id


async def _replace_places(session: AsyncSession, jobs: Sequence[Row]) -> None:
    locations = []
    job_ids = []
    for job in jobs:
        locations.append(job.location or "")
        job_ids.append(job.id)
    positions = await find_positions(session, locations)
    await session.execute(delete(JobPlace).where(JobPlace.job_id.in_(job_ids)))
    places = []
    changes = []
    for job in jobs:
        found = positions[job.location or ""]
        for latitude, longitude in found:
            places.append({"job_id": job.id, "latitude": latitude, "longitude": longitude})
        changes.append({"id": job.id, "placed_location": job.location})
    if places:
        await session.execute(insert(JobPlace), places)
    await session.execute(update(Job), changes)
