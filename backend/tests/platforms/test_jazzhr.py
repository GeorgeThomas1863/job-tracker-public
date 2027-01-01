import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone
from app.scrapers.platforms import jazzhr

BOARD = Board(Platform.jazzhr, "acme")
URL = "https://acme.applytojob.com/apply/Ab12/Engineer"
ROW = sample("jazzhr_listing.html")


async def test_lists_jobs_and_skips_a_row_without_a_link(caplog: pytest.LogCaptureFixture) -> None:
    html = ROW + '<li class="list-group-item"><h3>Broken</h3></li>'
    async with fake_site(lambda *args, **kwargs: reply(html)) as http:
        listing = await jazzhr.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    job = listing.jobs[0]
    assert (job.source_id, job.url, job.title) == ("Ab12", URL, "Engineer")
    assert (job.location, job.department) == ("Limaton, UK", "Engineering")
    assert job.country_codes == []
    assert job.is_remote is None
    assert "Skipped" in caplog.text


@pytest.mark.parametrize("embedded", [True, False])
async def test_reads_embedded_and_plain_html_descriptions(embedded: bool) -> None:
    html = '<div id="job-description"><div><p>Build things.</p></div></div>'
    if embedded:
        html = """<script type="application/ld+json">{"@type":"JobPosting",
        "description":"<p>Build things.</p>","datePosted":"2026-12-20"}</script>"""
    async with fake_site(lambda *args, **kwargs: reply(html)) as http:
        posting = await jazzhr.fetcher.fetch_posting(BOARD, URL, "Ab12", http)
    assert posting.description == "Build things."
    assert bool(posting.posted_at) == embedded


@pytest.mark.parametrize("status", [404, 410])
async def test_removed_posting_is_gone(status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply("", status)) as http:
        with pytest.raises(JobGone):
            await jazzhr.fetcher.fetch_posting(BOARD, URL, "Ab12", http)


@pytest.mark.parametrize("status", [200, 403])
async def test_challenge_is_an_error(status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply("Verify you are human", status)) as http:
        with pytest.raises(BoardError) as error:
            await jazzhr.fetcher.list_jobs(BOARD, http)
    assert not isinstance(error.value, JobGone)


async def test_a_total_larger_than_the_listing_is_incomplete() -> None:
    async with fake_site(lambda *args, **kwargs: reply(ROW + "<p>2 open positions</p>")) as http:
        listing = await jazzhr.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


@pytest.mark.parametrize("board_id", ["../evil", "acme.evil", "", "a/b", "acme?x=y"])
async def test_invalid_board_ids_make_no_requests(board_id: str) -> None:
    def answer(*args: object, **kwargs: object) -> None:
        pytest.fail("Invalid board ID made a request")

    async with fake_site(answer) as http:
        with pytest.raises(BoardError):
            await jazzhr.fetcher.list_jobs(Board(Platform.jazzhr, board_id), http)


async def test_an_external_listing_link_is_skipped(caplog: pytest.LogCaptureFixture) -> None:
    html = ROW.replace("/apply/Ab12/Engineer", "https://evil.example/apply/Ab12/Engineer")
    async with fake_site(lambda *args, **kwargs: reply(html)) as http:
        listing = await jazzhr.fetcher.list_jobs(BOARD, http)
    assert not listing.jobs
    assert not listing.is_complete
    assert "leaves board host" in caplog.text


async def test_an_external_redirect_is_refused_before_following() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        response = reply("", 302)
        response.headers["Location"] = "https://evil.example/job"
        return response

    async with fake_site(answer) as http:
        with pytest.raises(BoardError) as error:
            await jazzhr.fetcher.fetch_posting(BOARD, URL, "Ab12", http)
    assert not isinstance(error.value, JobGone)
    assert requested == [URL]


async def test_a_redirect_loop_ends_with_a_board_error() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        response = reply("", 302)
        response.headers["Location"] = URL
        return response

    async with fake_site(answer) as http:
        with pytest.raises(BoardError, match="Too many"):
            await jazzhr.fetcher.fetch_posting(BOARD, URL, "Ab12", http)
    assert len(requested) == 6


async def test_the_sites_removed_message_is_gone() -> None:
    async with fake_site(lambda *args, **kwargs: reply("This job is no longer available.")) as http:
        with pytest.raises(JobGone):
            await jazzhr.fetcher.fetch_posting(BOARD, URL, "Ab12", http)


async def test_a_timeout_is_a_board_error() -> None:
    from curl_cffi.requests.exceptions import Timeout

    async with fake_site(lambda *args, **kwargs: reply("")) as http:

        async def request(*args: object, **kwargs: object) -> Response:
            raise Timeout("Timed out")

        http.request = request
        with pytest.raises(BoardError, match="Timed out") as error:
            await jazzhr.fetcher.fetch_posting(BOARD, URL, "Ab12", http)
    assert not isinstance(error.value, JobGone)
