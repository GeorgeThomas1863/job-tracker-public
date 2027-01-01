import json
from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone, JobPosting
from app.scrapers.platforms import rippling

BOARD = Board(Platform.rippling, "testco")
JOB_URL = "https://ats.rippling.com/testco/jobs/job-1"


async def test_listing_reads_the_sites_fields() -> None:
    async with fake_site(lambda *args, **kwargs: reply(sample("rippling_listing.json"))) as http:
        listing = await rippling.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    job = listing.jobs[0]
    assert (job.source_id, job.url, job.title) == ("job-1", JOB_URL, "Engineer & Analyst")
    assert job.department == "Engineering"
    assert job.location == "Betaburg"
    assert job.country_codes == ["DE"]
    assert job.is_remote is True
    assert job.posted_at is None


async def test_walks_pages_and_merges_location_duplicates_even_on_a_duplicate_only_page() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        page = len(requested)
        requested.append(url)
        data = listing_page(page, 3)
        if page == 1:
            data["items"][0]["id"] = "job-1"
            data["items"][0]["locations"] = [
                {"name": "Papaville", "countryCode": "FR", "workplaceType": "REMOTE"}
            ]
        data["totalItems"] = 3
        return reply(data)

    async with fake_site(answer) as http:
        listing = await rippling.fetcher.list_jobs(BOARD, http)
    assert len(requested) == 3
    assert "page=0&pageSize=50" in requested[0]
    assert listing.is_complete
    assert [job.source_id for job in listing.jobs] == ["job-1", "job-3"]
    assert listing.jobs[0].location == "Betaburg; Papaville"
    assert listing.jobs[0].country_codes == ["DE", "FR"]


async def test_a_bad_row_is_logged_and_counted_as_unusable(
    caplog: pytest.LogCaptureFixture,
) -> None:
    data = listing_page(0, 1)
    data["items"].append({"id": "bad", "url": JOB_URL})
    data["totalItems"] = 2
    async with fake_site(lambda *args, **kwargs: reply(data)) as http:
        listing = await rippling.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert listing.is_complete
    assert "missing title" in caplog.text


@pytest.mark.parametrize("url", [None, "https://evil.com/job", "javascript:alert(1)"])
async def test_missing_or_foreign_links_are_skipped(url: str | None) -> None:
    data = listing_page(0, 1)
    data["items"][0]["url"] = url
    async with fake_site(lambda *args, **kwargs: reply(data)) as http:
        listing = await rippling.fetcher.list_jobs(BOARD, http)
    assert not listing.jobs
    assert not listing.is_complete


async def test_repeated_pages_stop_with_an_incomplete_listing() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        return reply(listing_page(0, 50))

    async with fake_site(answer) as http:
        listing = await rippling.fetcher.list_jobs(BOARD, http)
    assert len(requested) == 2
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_a_later_page_failure_keeps_jobs_and_cannot_close_missing_jobs() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if "page=1&" in url:
            return reply("Blocked", 403)
        return reply(listing_page(0, 2))

    async with fake_site(answer) as http:
        listing = await rippling.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


@pytest.mark.parametrize("data", [{"items": []}, {"items": [], "totalPages": "2"}, {}])
async def test_invalid_paging_is_a_board_error(data: dict) -> None:
    async with fake_site(lambda *args, **kwargs: reply(data)) as http:
        with pytest.raises(BoardError):
            await rippling.fetcher.list_jobs(BOARD, http)


async def test_a_short_listing_does_not_reach_the_reported_total() -> None:
    data = listing_page(0, 1)
    data["totalItems"] = 2
    async with fake_site(lambda *args, **kwargs: reply(data)) as http:
        listing = await rippling.fetcher.list_jobs(BOARD, http)
    assert not listing.is_complete


async def test_a_growing_page_count_stops_instead_of_extending_the_loop_forever() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        page = len(requested)
        requested.append(url)
        return reply(listing_page(page, page + 2))

    async with fake_site(answer) as http:
        listing = await rippling.fetcher.list_jobs(BOARD, http)
    assert len(requested) == 2
    assert not listing.is_complete


@pytest.mark.parametrize("body,status", [("Blocked", 403), ("<html>Checking</html>", 200)])
async def test_a_blocked_board_is_an_error(body: str, status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        with pytest.raises(BoardError):
            await rippling.fetcher.list_jobs(BOARD, http)


async def test_posting_reads_server_rendered_data_without_the_broken_detail_api() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        return reply(sample("rippling_posting.html"))

    async with fake_site(answer) as http:
        posting = await rippling.fetcher.fetch_posting(BOARD, "https://evil.com/", "job-1", http)
    assert requested == [JOB_URL]
    assert posting.description == "Build useful things.\n\nWe work worldwide."
    assert posting.posted_at == datetime(2026, 12, 20, tzinfo=UTC)
    assert posting.location == "Betaburg"


@pytest.mark.parametrize("status", [404, 410])
async def test_a_removed_public_posting_is_gone(status: int) -> None:
    with pytest.raises(JobGone):
        await fetch_posting("", status)


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ("", 403),
        ("<html>Checking your browser</html>", 200),
        ('<script id="__NEXT_DATA__">{"props":{"pageProps":{}}}</script>', 200),
    ],
)
async def test_a_block_or_missing_posting_is_not_removal(body: str, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(body, status)
    assert not isinstance(error.value, JobGone)


@pytest.mark.parametrize("board_id", ["../other", "testco?x=1", "testco/other", ""])
async def test_invalid_board_ids_are_rejected_before_requesting(board_id: str) -> None:
    async with fake_site(lambda *args, **kwargs: pytest.fail("unexpected request")) as http:
        with pytest.raises(BoardError, match="Invalid Rippling board"):
            await rippling.fetcher.list_jobs(Board(Platform.rippling, board_id), http)


async def fetch_posting(body: str, status: int = 200) -> JobPosting:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        return await rippling.fetcher.fetch_posting(BOARD, JOB_URL, "job-1", http)


def listing_page(page: int, pages: int) -> dict:
    data = json.loads(sample("rippling_listing.json"))
    data["items"][0]["id"] = f"job-{page + 1}"
    data["page"] = page
    data["totalPages"] = pages
    data["totalItems"] = pages
    return data


async def test_pay_is_read_from_the_posting_page() -> None:
    pay = (
        '"payRangeDetails":[{"location":"US","currency":"USD","frequency":"YEAR",'
        '"rangeStart":185000,"rangeEnd":240000}],"createdOn"'
    )
    posting = await fetch_posting(sample("rippling_posting.html").replace('"createdOn"', pay))
    assert posting.salary == "US: $185,000 - $240,000 USD (YEAR)"
