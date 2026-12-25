"""Jobs whose listing names no title, or only a guess at one."""

from collections.abc import Callable

import pytest
from builders import add_job
from sqlalchemy import select

from app.db import session_factory
from app.models import Job
from app.scrapers import descriptions
from app.scrapers.base import JobGone, JobPosting


@pytest.fixture
def reading(fetcher, make_listing: Callable, monkeypatch: pytest.MonkeyPatch):
    """A board listing three jobs without titles, whose pages answer in turn."""
    monkeypatch.setattr(descriptions, "TITLE_READ_PAUSE", 0)
    monkeypatch.setattr(descriptions, "MAX_TITLE_READS_AT_ONCE", 1)
    fetcher.description_in_listing = False
    fetcher.listings["acme"] = make_listing("1", "2", "3", title="")
    answers: list = []
    reads: list = []

    async def fetch() -> JobPosting:
        reads.append(1)
        answer = answers.pop(0) if answers else JobPosting("Work", title="Cook")
        if isinstance(answer, Exception):
            raise answer
        return answer

    fetcher.posting = fetch
    return answers, reads


async def stored_jobs() -> list[Job]:
    async with session_factory() as session:
        return list(await session.scalars(select(Job).order_by(Job.source_id)))


async def test_a_run_reads_only_so_many_pages_and_the_next_run_reads_the_rest(
    reading, make_company: Callable, scrape: Callable, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(descriptions, "MAX_TITLE_READS_PER_BOARD", 2)
    await make_company("acme")
    await scrape()
    assert [job.title for job in await stored_jobs()] == ["Cook", "Cook", ""]
    await scrape()
    await scrape()
    assert [job.title for job in await stored_jobs()] == ["Cook", "Cook", "Cook"]
    assert len(reading[1]) == 3


async def test_one_failing_page_does_not_fail_the_company_and_is_read_again(
    reading, make_company: Callable, scrape: Callable
) -> None:
    reading[0].append(RuntimeError("blocked"))
    await make_company("acme")
    run = await scrape()
    assert (run.boards_failed, run.boards_done) == (0, 1)
    assert [job.title for job in await stored_jobs()] == ["", "Cook", "Cook"]
    await scrape()
    assert [job.title for job in await stored_jobs()] == ["Cook", "Cook", "Cook"]


async def test_a_dead_link_that_stays_listed_is_not_read_again(
    reading, make_company: Callable, scrape: Callable
) -> None:
    reading[0].append(JobGone("404"))
    await make_company("acme")
    await scrape()
    await scrape()
    assert len(reading[1]) == 3


async def test_a_stop_request_ends_the_reading(
    reading, make_company: Callable, scrape: Callable, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def stopping(*_: object) -> bool:
        return bool(reading[1])

    monkeypatch.setattr("app.scrapers.runner._is_stopping", stopping)
    await make_company("acme")
    await scrape()
    assert len(reading[1]) == 1


@pytest.mark.parametrize(
    ("title", "is_guess", "expected"),
    [("Cook Guess", True, "Head Chef"), ("", False, "Head Chef"), ("Chef", False, "Chef")],
)
async def test_the_posting_replaces_only_a_guessed_or_missing_title(
    fetcher, make_company: Callable, title: str, is_guess: bool, expected: str
) -> None:
    async def fetch() -> JobPosting:
        return JobPosting("Work", title="Head Chef")

    fetcher.description_in_listing = False
    fetcher.posting = fetch
    job = await add_job(await make_company("acme"), title=title, is_title_guessed=is_guess)
    await descriptions.ensure_description(job.id, http=None)
    assert (await stored_jobs())[0].title == expected


@pytest.mark.parametrize("is_guess", [True, False])
async def test_a_later_listing_does_not_put_a_guess_over_a_real_title(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable, is_guess: bool
) -> None:
    fetcher.listings["acme"] = make_listing(
        "1", title="Guess" if is_guess else "", is_title_guessed=is_guess
    )
    await add_job(await make_company("acme"), source_id="1", title="Head Chef")
    await scrape()
    assert (await stored_jobs())[0].title == "Head Chef"


async def test_a_new_guess_replaces_an_old_guess(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    fetcher.listings["acme"] = make_listing("1", title="New", is_title_guessed=True)
    company = await make_company("acme")
    await add_job(company, source_id="1", title="Old", is_title_guessed=True)
    await scrape()
    assert (await stored_jobs())[0].title == "New"
