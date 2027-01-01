from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone, JobPosting
from app.scrapers.platforms import pinpoint

BOARD = Board(Platform.pinpoint, "acme")
OWN_HOST = Board(Platform.pinpoint, "acme", "jobs.acme.com")
JOB_URL = "https://acme.pinpointhq.com/en/postings/aaa"


@pytest.mark.parametrize(
    ("board", "origin"),
    [(BOARD, "https://acme.pinpointhq.com"), (OWN_HOST, "https://jobs.acme.com")],
)
async def test_the_listing_is_one_request_on_the_boards_own_host(board: Board, origin: str) -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        return reply(sample("pinpoint_postings.json"))

    async with fake_site(answer) as http:
        listing = await pinpoint.fetcher.list_jobs(board, http)
    assert requested == [f"{origin}/postings.json"]
    assert listing.is_complete
    assert [job.url for job in listing.jobs] == [
        f"{origin}/en/postings/aaa",
        f"{origin}/en/postings/bbb",
    ]
    first, second = listing.jobs
    assert (first.location, first.department, first.is_remote) == (
        "Muestra, Community of Muestra",
        "Engineering",
        False,
    )
    assert first.salary == "£75,000 - £95,000 / year"
    assert first.description is None
    assert (second.location, second.is_remote) == ("APAC-Japan-Field based", True)
    assert second.salary == "$100,000 - $120,000"


async def test_a_posting_link_off_the_board_is_skipped() -> None:
    row = {"id": "1", "title": "Nurse", "path": "https://elsewhere.com/1"}
    async with fake_site(lambda *args, **kwargs: reply({"data": [row]})) as http:
        listing = await pinpoint.fetcher.list_jobs(BOARD, http)
    assert not listing.jobs
    assert not listing.is_complete


async def test_a_posting_has_its_description_and_date() -> None:
    posting = await fetch_posting(sample("pinpoint_posting.html"))
    assert posting.description == "Description\nBuild things."
    assert posting.posted_at == datetime(2026, 5, 29, 9, 14, 28, tzinfo=UTC)


@pytest.mark.parametrize("status", [404, 410])
async def test_a_removed_posting_is_gone(status: int) -> None:
    with pytest.raises(JobGone):
        await fetch_posting("", status)


@pytest.mark.parametrize(("body", "status"), [("", 403), ("<title>Just a moment</title>", 200)])
async def test_a_block_is_not_mistaken_for_removal(body: str, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(body, status)
    assert not isinstance(error.value, JobGone)


async def fetch_posting(body: str, status: int = 200) -> JobPosting:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        return await pinpoint.fetcher.fetch_posting(BOARD, JOB_URL, "501", http)
