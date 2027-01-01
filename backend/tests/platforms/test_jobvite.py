import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone
from app.scrapers.platforms import jobvite

BOARD = Board(Platform.jobvite, "acme")
URL = "https://jobs.jobvite.com/acme/job/o123"
NAME = '<a href="/acme/job/o123">Engineer</a>'
LOCATION = '<div class="jv-job-list-location">Papaville, France</div>'


@pytest.mark.parametrize(
    "html",
    [
        (
            f'<table><tr><td class="jv-job-list-name">{NAME}</td><td '
            'class="jv-job-list-location">Papaville, France</td></tr></table>'
        ),
        (
            '<li><a class="row" href="/acme/job/o123"><div class="jv-job-list-name">'
            f"Engineer</div>{LOCATION}</a></li>"
        ),
        f'<div class="jv-job-item"><div class="jv-job-list-name">{NAME}</div>{LOCATION}</div>',
    ],
)
async def test_lists_all_three_layouts(html: str) -> None:
    async with fake_site(lambda *args, **kwargs: reply(html)) as http:
        listing = await jobvite.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    job = listing.jobs[0]
    assert (job.source_id, job.url, job.title) == ("o123", URL, "Engineer")
    assert job.location == "Papaville, France"
    assert job.country_codes == []


async def test_search_fallback_walks_pages_and_stops_on_a_repeat() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        if url.endswith("/jobs"):
            return reply('<div class="jv-search"></div>')
        number = "o456" if "page=2" in url or "page=3" in url else "o123"
        return reply(
            f'<div class="jv-job-item"><div class="jv-job-list-name">'
            f"{NAME.replace('o123', number)}</div>{LOCATION}</div>"
        )

    async with fake_site(answer) as http:
        listing = await jobvite.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 2
    assert not listing.is_complete
    assert len(requested) == 4


@pytest.mark.parametrize("embedded", [True, False])
async def test_reads_embedded_and_html_postings(embedded: bool) -> None:
    html = '<div class="jv-job-detail-description"><div><p>Build things.</p></div></div>'
    if embedded:
        html = """<script type="application/ld+json">{"@type":"JobPosting",
        "description":"<p>Build things.</p>","datePosted":"2026-12-20"}</script>"""
    async with fake_site(lambda *args, **kwargs: reply(html)) as http:
        posting = await jobvite.fetcher.fetch_posting(BOARD, URL, "o123", http)
    assert posting.description == "Build things."


@pytest.mark.parametrize("status", [404, 410, 303])
async def test_removed_posting_is_gone(status: int) -> None:
    response = reply("", status)
    response.headers["Location"] = "/acme/jobs"
    async with fake_site(lambda *args, **kwargs: response) as http:
        with pytest.raises(JobGone):
            await jobvite.fetcher.fetch_posting(BOARD, URL, "o123", http)


async def test_blocked_posting_is_not_gone() -> None:
    async with fake_site(lambda *args, **kwargs: reply("Challenge", 403)) as http:
        with pytest.raises(BoardError) as error:
            await jobvite.fetcher.fetch_posting(BOARD, URL, "o123", http)
    assert not isinstance(error.value, JobGone)


async def test_bad_rows_are_logged_and_counted_as_unusable(
    caplog: pytest.LogCaptureFixture,
) -> None:
    html = sample("jobvite_listing.html") + '<div class="jv-job-list-name">Broken</div>'
    async with fake_site(lambda *args, **kwargs: reply(html)) as http:
        listing = await jobvite.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert listing.jobs[0].department == "Engineering"
    assert listing.is_complete
    assert "Skipped" in caplog.text


async def test_a_failed_later_search_page_keeps_jobs_but_is_incomplete() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if url.endswith("/jobs"):
            return reply('<div class="jv-search"></div>')
        if "page=1" in url:
            return reply(sample("jobvite_listing.html"))
        return reply("Blocked", 403)

    async with fake_site(answer) as http:
        listing = await jobvite.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_an_empty_search_page_finishes_a_complete_listing() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if "page=1" in url:
            return reply(sample("jobvite_listing.html"))
        return reply('<div class="jv-job-list">No open positions</div>')

    async with fake_site(answer) as http:
        listing = await jobvite.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert listing.is_complete


@pytest.mark.parametrize("listing_path", ["jobs", "search"])
@pytest.mark.parametrize(
    "body",
    [
        '<div class="jv-error">Unable to load jobs</div>',
        '<div class="jv-job-list"></div><script>loadJobs()</script>',
        '<div class="jv-search"></div><script>const emptyMessage = "No jobs";</script>',
        '<div class="jv-error">No jobs could be loaded due to an error.</div>',
    ],
)
async def test_ambiguous_later_pages_keep_the_listing_incomplete(
    listing_path: str, body: str
) -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if url.endswith("/jobs"):
            if listing_path == "search":
                return reply('<div class="jv-search"></div>')
            return reply(sample("jobvite_listing.html") + '<a href="?page=2">Next</a>')
        if "page=1" in url:
            return reply(sample("jobvite_listing.html"))
        return reply(body)

    async with fake_site(answer) as http:
        listing = await jobvite.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["o123"]
    assert not listing.is_complete


async def test_a_repeated_page_cannot_recount_bad_rows_toward_the_total() -> None:
    html = sample("jobvite_listing.html") + '<div class="jv-job-list-name">Broken</div>'
    html += "<p>3 open positions</p>"

    def answer(method: str, url: str, **kwargs: object) -> Response:
        return reply('<div class="jv-search"></div>' if url.endswith("/jobs") else html)

    async with fake_site(answer) as http:
        listing = await jobvite.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


@pytest.mark.parametrize("board_id", ["../evil", "acme.evil", "", "a/b", "acme?x=y"])
async def test_invalid_board_ids_make_no_requests(board_id: str) -> None:
    def answer(*args: object, **kwargs: object) -> None:
        pytest.fail("Invalid board ID made a request")

    async with fake_site(answer) as http:
        with pytest.raises(BoardError):
            await jobvite.fetcher.list_jobs(Board(Platform.jobvite, board_id), http)


async def test_a_client_rendered_shell_uses_search_and_reaches_the_reported_total() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        if url.endswith("/jobs"):
            return reply('<html><div id="app"></div></html>')
        html = sample("jobvite_listing.html")
        if "page=2" in url:
            html = html.replace("o123", "o456")
        return reply(html + "<p>Showing 1 - 1 of 2</p>")

    async with fake_site(answer) as http:
        listing = await jobvite.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["o123", "o456"]
    assert listing.is_complete
    assert len(requested) == 3


@pytest.mark.parametrize("body", ["Challenge", "<title>Just a moment...</title>"])
async def test_a_successful_http_status_does_not_make_a_challenge_a_posting(body: str) -> None:
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        with pytest.raises(BoardError) as error:
            await jobvite.fetcher.fetch_posting(BOARD, URL, "o123", http)
    assert not isinstance(error.value, JobGone)


async def test_an_external_posting_url_makes_no_request() -> None:
    def answer(*args: object, **kwargs: object) -> Response:
        pytest.fail("Requested an external URL")

    async with fake_site(answer) as http:
        with pytest.raises(BoardError):
            await jobvite.fetcher.fetch_posting(BOARD, "https://evil.example/job", "o123", http)


async def test_an_external_redirect_is_not_mistaken_for_a_removed_posting() -> None:
    response = reply("", 302)
    response.headers["Location"] = "https://evil.example/acme/jobs"
    async with fake_site(lambda *args, **kwargs: response) as http:
        with pytest.raises(BoardError) as error:
            await jobvite.fetcher.fetch_posting(BOARD, URL, "o123", http)
    assert not isinstance(error.value, JobGone)
