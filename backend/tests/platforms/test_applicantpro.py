from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting
from app.scrapers.platforms import applicantpro

BOARD = Board(Platform.applicantpro, "acme")
JOB_URL = "https://acme.applicantpro.com/jobs/101.html"
DETAILS = {
    "success": True,
    "data": {
        "description": "<p>Run the network.</p>",
        "benefits": "<p>Dental.</p>",
        "startDateRef": "03-Sep-2026",
    },
}


async def test_every_card_is_listed_whatever_order_its_lines_are_in() -> None:
    sent = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        sent.append((url, kwargs["headers"]))
        return reply(sample("applicantpro_listing.html"))

    listing = await list_jobs(answer)
    assert sent == [
        (
            "https://acme.applicantpro.com/jobs/view.php?n=jobListings&f=getListings",
            {"X-Requested-With": "XMLHttpRequest"},
        )
    ]
    assert listing.is_complete
    first, second = listing.jobs
    assert (first.source_id, first.url, first.title) == ("101", JOB_URL, "Network Engineer")
    assert (first.location, first.country_codes) == ("Tangoton, GA, USA", ["US"])
    assert (second.location, second.country_codes) == ("Pruéba D.F., MEX", ["MX"])


async def test_fewer_cards_than_the_stated_total_is_incomplete() -> None:
    page = sample("applicantpro_listing.html").replace("2 Total", "3 Total")
    listing = await list_jobs(lambda *args, **kwargs: reply(page))
    assert len(listing.jobs) == 2
    assert not listing.is_complete


async def test_a_card_that_leads_off_the_board_is_skipped() -> None:
    page = sample("applicantpro_listing.html").replace(
        "https://acme.applicantpro.com/jobs/101.html", "https://evil.example/jobs/101.html"
    )
    listing = await list_jobs(lambda *args, **kwargs: reply(page))
    assert [job.source_id for job in listing.jobs] == ["102"]
    assert not listing.is_complete


async def test_a_page_without_a_job_list_is_an_error() -> None:
    with pytest.raises(BoardError):
        await list_jobs(lambda *args, **kwargs: reply("<html>Welcome</html>"))


async def test_a_posting_takes_its_text_from_the_details_and_pay_from_the_page() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        if url == JOB_URL:
            return reply(sample("applicantpro_posting.html"))
        return reply(DETAILS)

    posting = await fetch_posting(answer)
    assert requested[1] == "https://acme.applicantpro.com/core/jobs/14569/101/job-details"
    assert posting.description == "Run the network.\n\nDental."
    assert posting.salary == "91,440-114,300 per year"
    assert posting.posted_at == datetime(2026, 9, 3, tzinfo=UTC)


@pytest.mark.parametrize("status", [404, 410])
async def test_a_removed_posting_is_gone(status: int) -> None:
    with pytest.raises(JobGone):
        await fetch_posting(lambda *args, **kwargs: reply("", status))


@pytest.mark.parametrize(("body", "status"), [("", 403), ("<html>Checking</html>", 200)])
async def test_a_block_is_not_mistaken_for_removal(body: str, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(lambda *args, **kwargs: reply(body, status))
    assert not isinstance(error.value, JobGone)


async def list_jobs(answer) -> BoardListing:
    async with fake_site(answer) as http:
        return await applicantpro.fetcher.list_jobs(BOARD, http)


async def fetch_posting(answer) -> JobPosting:
    async with fake_site(answer) as http:
        return await applicantpro.fetcher.fetch_posting(BOARD, JOB_URL, "101", http)
