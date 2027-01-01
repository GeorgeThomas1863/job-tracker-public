from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting
from app.scrapers.platforms import paylocity

GUID = "3d150f3c-07b0-41cd-8577-9a90b874401e"
BOARD = Board(Platform.paylocity, GUID)
ORIGIN = "https://recruiting.paylocity.com"
JOB_URL = f"{ORIGIN}/Recruiting/Jobs/Details/101"


async def test_every_job_in_the_page_data_is_listed() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        return reply(sample("paylocity_listing.html"))

    listing = await list_jobs(answer)
    assert requested == [f"{ORIGIN}/Recruiting/Jobs/All/{GUID}"]
    assert listing.is_complete
    first, second = listing.jobs
    assert (first.source_id, first.url, first.title) == ("101", JOB_URL, "Network Engineer")
    assert (first.location, first.country_codes, first.is_remote) == ("Oscarton, FL", ["US"], False)
    assert first.department == "Operations"
    assert first.posted_at == datetime(2026, 12, 20, 16, tzinfo=UTC)
    assert (second.title, second.location, second.is_remote) == (
        "Analyst & Planner",
        "Alphaton, TX",
        True,
    )


async def test_a_bad_row_leaves_the_listing_incomplete() -> None:
    page = sample("paylocity_listing.html").replace('"JobTitle":"Network Engineer",', "")
    listing = await list_jobs(lambda *args, **kwargs: reply(page))
    assert [job.source_id for job in listing.jobs] == ["102"]
    assert not listing.is_complete


async def test_a_board_on_its_own_host_is_read_there() -> None:
    board = Board(Platform.paylocity, GUID, "2000recruiting.paylocity.com")
    async with fake_site(lambda *args, **kwargs: reply(sample("paylocity_listing.html"))) as http:
        listing = await paylocity.fetcher.list_jobs(board, http)
    assert listing.jobs[0].url.startswith("https://2000recruiting.paylocity.com/")


@pytest.mark.parametrize(("body", "status"), [("", 403), ("<html>Checking</html>", 200)])
async def test_a_blocked_listing_is_an_error(body: str, status: int) -> None:
    with pytest.raises(BoardError):
        await list_jobs(lambda *args, **kwargs: reply(body, status))


async def test_a_board_id_that_is_not_a_guid_is_refused() -> None:
    async with fake_site(lambda *args, **kwargs: reply("")) as http:
        with pytest.raises(BoardError):
            await paylocity.fetcher.list_jobs(Board(Platform.paylocity, "../x"), http)


async def test_a_posting_uses_the_embedded_job() -> None:
    body = (
        '<script type="application/ld+json">{"@type": "JobPosting",'
        ' "description": "<p>Run the network.</p>", "baseSalary": {"currency": "USD",'
        ' "value": {"value": 18, "unitText": "HOUR"}}}</script>'
    )
    posting = await fetch_posting(reply(body))
    assert posting.description == "Run the network."
    assert posting.salary == "$18 USD (HOUR)"


async def test_a_posting_without_an_embedded_job_is_read_from_the_page() -> None:
    posting = await fetch_posting(reply(sample("paylocity_posting.html")))
    assert posting.description == (
        "Job Type\n\nFull-time\n\nDescription\n\nRun the network.\n\nRequirements\n\nFive years."
    )


async def test_a_redirect_to_job_not_found_means_the_posting_is_gone() -> None:
    response = reply("", 302)
    response.headers["Location"] = "/Recruiting/Jobs/JobNotFound"
    with pytest.raises(JobGone):
        await fetch_posting(response)


async def test_a_blocked_posting_is_not_mistaken_for_removal() -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(reply("", 403))
    assert not isinstance(error.value, JobGone)


async def list_jobs(answer) -> BoardListing:
    async with fake_site(answer) as http:
        return await paylocity.fetcher.list_jobs(BOARD, http)


async def fetch_posting(response: Response) -> JobPosting:
    async with fake_site(lambda *args, **kwargs: response) as http:
        return await paylocity.fetcher.fetch_posting(BOARD, JOB_URL, "101", http)
