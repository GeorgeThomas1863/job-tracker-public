from collections.abc import Callable
from itertools import count

import pytest
from builders import add_company, add_job, add_profile
from sqlalchemy import select

from app.db import session_factory
from app.enums import DescriptionState
from app.models import AiUsage, Job, UserJob


@pytest.fixture
def add_seeker(make_user: Callable) -> Callable:
    async def create(*titles: str, verified: bool = True, confirmed: bool = True, **fields):
        user = await make_user(verified=verified)
        await add_profile(user.id, confirmed=confirmed, target_titles=list(titles), **fields)
        return user

    return create


@pytest.fixture(name="add_job")
def add_job_fixture(database: None) -> Callable:
    numbers = count(1)

    async def create(title: str = "Nurse", *, company: str = "Example", **fields) -> Job:
        number = next(numbers)
        values = {
            "title": title,
            "source_id": str(number),
            "url": f"https://example.com/{number}",
            "description": f"Duties of job {number}",
            "description_state": DescriptionState.fetched,
            **fields,
        }
        return await add_job(await add_company(name=company), **values)

    return create


@pytest.fixture
def matches_of() -> Callable:
    async def read(user) -> dict[int, UserJob]:
        async with session_factory() as session:
            rows = await session.scalars(select(UserJob).where(UserJob.user_id == user.id))
            return {row.job_id: row for row in rows}

    return read


@pytest.fixture
def paid_calls() -> Callable:
    async def read(user) -> list[tuple[int | None, str]]:
        async with session_factory() as session:
            rows = await session.scalars(
                select(AiUsage).where(AiUsage.user_id == user.id).order_by(AiUsage.id)
            )
            return [(row.job_id, row.purpose.value) for row in rows]

    return read
