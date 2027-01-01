import json
from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone, JobPosting
from app.scrapers.platforms import bamboohr

BOARD = Board(Platform.bamboohr, "testco")
JOB_URL = "https://testco.bamboohr.com/careers/12"


async def test_lists_domestic_and_international_jobs_without_fetching_details() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        return reply(sample("bamboohr_listing.json"))

    async with fake_site(answer) as http:
        listing = await bamboohr.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert len(listing.jobs) == 2
    first, second = listing.jobs
    assert (first.source_id, first.url, first.title) == ("12", JOB_URL, "Engineer & Analyst")
    assert first.country_codes == ["US"]
    assert first.is_remote is True
    assert first.posted_at is None
    assert second.location == "Betaburg, Germany"
    assert second.country_codes == ["DE"]
    assert second.is_remote is None
    assert requested == ["https://testco.bamboohr.com/careers/list"]


async def test_a_bad_row_is_logged_and_makes_the_single_answer_incomplete(
    caplog: pytest.LogCaptureFixture,
) -> None:
    data = json.loads(sample("bamboohr_listing.json"))
    del data["result"][0]["jobOpeningName"]
    async with fake_site(lambda *args, **kwargs: reply(data)) as http:
        listing = await bamboohr.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["13"]
    assert not listing.is_complete
    assert "missing title" in caplog.text


@pytest.mark.parametrize("total", [0, 3])
async def test_an_empty_or_short_listing_is_incomplete(total: int) -> None:
    data = json.loads(sample("bamboohr_listing.json"))
    data["meta"]["totalCount"] = total
    if not total:
        data["result"] = []
    async with fake_site(lambda *args, **kwargs: reply(data)) as http:
        listing = await bamboohr.fetcher.list_jobs(BOARD, http)
    assert not listing.is_complete


async def test_posting_supplies_the_date_and_international_location() -> None:
    posting = await fetch_posting(sample("bamboohr_posting.json"))
    assert posting.description == "Build useful things.\nWork worldwide."
    assert posting.posted_at == datetime(2026, 12, 20, tzinfo=UTC)
    assert posting.location == "Betaburg, Germany"


@pytest.mark.parametrize("body,status", [("Blocked", 403), ("<html>Checking</html>", 200)])
async def test_a_blocked_board_is_an_error(body: str, status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        with pytest.raises(BoardError):
            await bamboohr.fetcher.list_jobs(BOARD, http)


@pytest.mark.parametrize("status", [404, 410])
async def test_a_removed_posting_is_gone(status: int) -> None:
    with pytest.raises(JobGone):
        await fetch_posting("", status)


@pytest.mark.parametrize(
    ("body", "status"),
    [("", 403), ("<html>Checking your browser</html>", 200), ({"result": {}}, 200)],
)
async def test_a_block_or_missing_opening_is_not_removal(body: str | dict, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(body, status)
    assert not isinstance(error.value, JobGone)


@pytest.mark.parametrize("board_id", ["../other", "testco.evil.com", "testco@evil.com", ""])
async def test_rejects_invalid_board_ids_before_requesting(board_id: str) -> None:
    async with fake_site(lambda *args, **kwargs: pytest.fail("unexpected request")) as http:
        with pytest.raises(BoardError, match="Invalid BambooHR board"):
            await bamboohr.fetcher.list_jobs(Board(Platform.bamboohr, board_id), http)


async def test_posting_uses_the_board_host_instead_of_an_untrusted_link() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        return reply(sample("bamboohr_posting.json"))

    async with fake_site(answer) as http:
        await bamboohr.fetcher.fetch_posting(BOARD, "https://evil.com/12", "12", http)
    assert requested == [f"{JOB_URL}/detail"]


async def fetch_posting(body: str | dict, status: int = 200) -> JobPosting:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        return await bamboohr.fetcher.fetch_posting(BOARD, JOB_URL, "12", http)


async def test_pay_is_read_from_the_posting_page() -> None:
    data = json.loads(sample("bamboohr_posting.json"))
    data["result"]["jobOpening"]["compensation"] = "$90,000 a year"
    posting = await fetch_posting(data)
    assert posting.salary == "$90,000 a year"
