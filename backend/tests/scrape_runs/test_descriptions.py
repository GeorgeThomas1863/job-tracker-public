import asyncio
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from builders import add_job
from sqlalchemy import select

from app.db import engine, session_factory
from app.models import Job
from app.scrapers.base import JobGone, JobPosting
from app.scrapers.descriptions import ensure_description


@pytest.fixture
def make_job(make_company: Callable) -> Callable:
    async def create() -> int:
        company = await make_company("acme")
        return (await add_job(company, title="Cook")).id

    return create


async def describe(job_id: int) -> tuple[str | None, Job]:
    await ensure_description(job_id, http=None)
    async with session_factory() as session:
        job = await session.get(Job, job_id)
        return job.description, job


async def test_two_users_needing_a_description_fetch_it_once(fetcher, make_job: Callable) -> None:
    calls = []

    async def fetch() -> JobPosting:
        calls.append(1)
        await asyncio.sleep(0.2)
        return JobPosting(description="<p>Cook meals</p>")

    fetcher.description_in_listing = False
    fetcher.posting = fetch
    job_id = await make_job()
    results = await asyncio.gather(describe(job_id), describe(job_id))
    assert [text for text, _ in results] == ["Cook meals", "Cook meals"]
    assert len(calls) == 1


async def test_a_job_that_is_gone_is_marked_closed(fetcher, make_job: Callable) -> None:
    async def fetch() -> JobPosting:
        raise JobGone("404")

    fetcher.description_in_listing = False
    fetcher.posting = fetch
    text, job = await describe(await make_job())
    assert text is None
    assert job.closed_at is not None


async def test_a_platform_with_descriptions_in_its_listing_is_not_asked_again(
    fetcher, make_job: Callable
) -> None:
    text, job = await describe(await make_job())
    assert (text, job.closed_at) == (None, None)


async def test_no_connection_or_row_lock_is_held_while_the_site_answers(
    fetcher, make_job: Callable
) -> None:
    held = []

    async def fetch() -> JobPosting:
        held.append(engine.pool.checkedout())
        return JobPosting(description="Cook meals")

    fetcher.description_in_listing = False
    fetcher.posting = fetch
    await ensure_description(await make_job(), http=None)
    assert held == [0]


async def test_the_posting_page_sets_the_true_date_and_fills_an_unnamed_location(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    guessed, true_date = datetime(2026, 11, 1, tzinfo=UTC), datetime(2025, 3, 1, tzinfo=UTC)

    async def fetch() -> JobPosting:
        return JobPosting("Cook meals", posted_at=true_date, location="Remote - US")

    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", location="3 Locations", posted_at=guessed)
    await scrape()
    async with session_factory() as session:
        job_id = await session.scalar(select(Job.id))
    fetcher.description_in_listing = False
    fetcher.posting = fetch
    await ensure_description(job_id, http=None)
    await scrape()

    _, job = await describe(job_id)
    assert job.posted_at == true_date
    assert (job.location, job.country_codes, job.is_remote) == ("Remote - US", ["US"], True)


async def test_pay_on_the_posting_page_is_stored_when_the_job_has_none(
    fetcher, make_company: Callable
) -> None:
    async def fetch() -> JobPosting:
        return JobPosting("Cook meals", salary="$20 - $25 USD")

    fetcher.description_in_listing = False
    fetcher.posting = fetch
    company = await make_company("acme")
    unpaid = (await add_job(company, title="Cook")).id
    paid = (await add_job(company, title="Chef", salary="$30 - $40 USD")).id

    _, first = await describe(unpaid)
    _, second = await describe(paid)

    assert (first.salary, second.salary) == ("$20 - $25 USD", "$30 - $40 USD")
