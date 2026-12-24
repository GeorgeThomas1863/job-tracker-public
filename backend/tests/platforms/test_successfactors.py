import json
from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone, JobPosting
from app.scrapers.locations import infer_location
from app.scrapers.platforms import successfactors

BOARD = Board(Platform.successfactors, "https://careers.example.com/")
JOB_URL = "https://careers.example.com/job/Inspector/1420267600/"
UNAVAILABLE = (
    "<p>Sorry, this position has either been filled or is not available in your browser "
    "language.</p>"
)


async def test_an_html_site_is_paged_by_its_own_page_size() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        page = sample("successfactors_search.html")
        if url.endswith("startrow=2"):
            page = page.replace("1420267600", "1500000000").replace("1453374700", "1420267600")
        return reply(page)

    async with fake_site(answer) as http:
        listing = await successfactors.fetcher.list_jobs(BOARD, http)
    assert [url.rsplit("=", 1)[1] for url in requested] == ["0", "2"]
    assert [job.source_id for job in listing.jobs] == ["1420267600", "1453374700", "1500000000"]
    assert listing.is_complete
    first, second = listing.jobs[:2]
    assert first.location == "Newport News, Virginia, United States"
    assert first.posted_at == datetime(2026, 12, 20, tzinfo=UTC)
    assert infer_location(second.location)[1]


async def test_an_api_site_builds_links_without_a_slash_from_the_title() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if method == "GET":
            return reply("<script>j2w.searchResultsUnify()</script>")
        return reply(sample("successfactors_api.json"))

    async with fake_site(answer) as http:
        listing = await successfactors.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    job = listing.jobs[0]
    assert job.url == "https://careers.example.com/job/Operator%20I%20II/1120-en_US"
    assert job.location == "Menoken, ND, USA, 58558"
    assert job.posted_at == datetime(2026, 8, 14, tzinfo=UTC)


async def test_a_block_page_is_not_an_empty_board() -> None:
    async with fake_site(lambda *args, **kwargs: reply("<h1>Access denied</h1>")) as http:
        with pytest.raises(BoardError):
            await successfactors.fetcher.list_jobs(BOARD, http)


async def test_a_posting_is_read_as_plain_text() -> None:
    posting = await fetch_posting(
        lambda *args, **kwargs: reply(sample("successfactors_posting.html"))
    )
    assert posting.description == "Inspect the nuclear welds.\nDay shift."
    assert posting.location == "Newport News, VA"
    assert posting.posted_at == datetime(2026, 12, 23, 8, tzinfo=UTC)


async def test_a_language_notice_is_retried_in_english() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if url.endswith("?locale=en_US"):
            return reply(sample("successfactors_posting.html"))
        return reply(UNAVAILABLE)

    posting = await fetch_posting(answer)
    assert posting.description.startswith("Inspect")


@pytest.mark.parametrize(
    ("body", "status"),
    [
        (UNAVAILABLE, 200),
        ("<p>The job is no longer available.</p>", 200),
        ("", 404),
        ("", 410),
    ],
)
async def test_a_removed_posting_is_gone(body: str, status: int) -> None:
    with pytest.raises(JobGone):
        await fetch_posting(lambda *args, **kwargs: reply(body, status))


@pytest.mark.parametrize(("body", "status"), [("", 403), ("<h1>Checking</h1>", 200)])
async def test_a_block_is_not_mistaken_for_removal(body: str, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(lambda *args, **kwargs: reply(body, status))
    assert not isinstance(error.value, JobGone)


async def fetch_posting(answer) -> JobPosting:
    async with fake_site(answer) as http:
        return await successfactors.fetcher.fetch_posting(BOARD, JOB_URL, "1420267600", http)


async def test_a_job_link_to_another_site_is_skipped() -> None:
    page = sample("successfactors_search.html")
    page = page.replace('href="/job/', 'href="http://10.0.0.1/job/')
    async with fake_site(lambda *args, **kwargs: reply(page)) as http:
        listing = await successfactors.fetcher.list_jobs(BOARD, http)
    assert not listing.jobs


async def test_one_row_without_a_title_does_not_fail_the_board() -> None:
    rows = json.loads(sample("successfactors_api.json"))
    rows["jobSearchResult"].append({"response": {"id": "9"}})
    rows["totalJobs"] = len(rows["jobSearchResult"])

    def answer(method: str, url: str, **kwargs: object) -> Response:
        if method == "GET":
            return reply("<script>j2w.searchResultsUnify()</script>")
        return reply(rows)

    async with fake_site(answer) as http:
        listing = await successfactors.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert len(listing.jobs) == rows["totalJobs"] - 1
