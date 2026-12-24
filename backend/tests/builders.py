"""Saves the rows that tests in several folders need."""

from uuid import UUID, uuid4

from app.db import session_factory
from app.enums import Platform
from app.models import Base, Company, Job, Profile, UserJob
from app.models.base import utc_now


async def add_company(
    board_id: str | None = None, *, name: str = "Example", platform: Platform = Platform.lever
) -> Company:
    return await save(Company(name=name, platform=platform, board_id=board_id or uuid4().hex))


async def add_job(company: Company, **fields: object) -> Job:
    values = {
        "source_id": uuid4().hex,
        "url": "https://example.com/job",
        "title": "Engineer",
        **fields,
    }
    return await save(Job(company_id=company.id, **values))


async def add_profile(user_id: UUID, *, confirmed: bool = True, **fields: object) -> Profile:
    confirmed_at = utc_now() if confirmed else None
    return await save(Profile(user_id=user_id, confirmed_at=confirmed_at, **fields))


async def add_match(user_id: UUID, job_id: int, **fields: object) -> UserJob:
    values = {"profile_version": 1, **fields}
    return await save(UserJob(user_id=user_id, job_id=job_id, **values))


async def save[Row: Base](row: Row) -> Row:
    async with session_factory() as session:
        session.add(row)
        await session.commit()
    return row
