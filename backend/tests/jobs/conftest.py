from collections.abc import Callable

import pytest
from builders import add_company, add_job, add_match

from app.models.jobs import Job


@pytest.fixture(name="add_job")
def add_job_fixture() -> Callable:
    return create_matched_job


@pytest.fixture(name="add_match")
def add_match_fixture() -> Callable:
    return create_match


async def create_matched_job(user, *, company_name: str = "Example", **fields: object) -> Job:
    match_names = ("score", "status", "hidden_at", "notes")
    match_fields = {name: fields.pop(name) for name in match_names if name in fields}
    job = await add_job(await add_company(name=company_name), **fields)
    await create_match(user, job, **match_fields)
    return job


async def create_match(user, job: Job, *, score: int | None = 80, **fields: object) -> None:
    await add_match(user.id, job.id, score=score, **fields)
