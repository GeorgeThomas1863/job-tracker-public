from urllib.parse import parse_qs, urlsplit

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone
from app.scrapers.platforms import legacyicims

BOARD = Board(Platform.legacyicims, "acme", "careers-acme.icims.com")
URL = "https://careers-acme.icims.com/jobs/12/engineer/job"


@pytest.mark.parametrize("starts_with_bad_rows", [False, True])
@pytest.mark.parametrize("total_extra", [None, 0, 1])
async def test_unusable_pages_do_not_hide_later_jobs(
    starts_with_bad_rows: bool,
    total_extra: int | None,
) -> None:
    pages = [] if starts_with_bad_rows else [f'<a href="{URL}">Engineer</a>']
    bad_page = len(pages)
    pages.extend(
        [
            '<a href="/jobs/13/bad/job"></a>',
            '<a href="/jobs/14/bad/job"></a>',
            '<a href="/jobs/15/later/job">Later engineer</a>',
            "No jobs found",
        ]
    )
    if total_extra is not None:
        pages[bad_page] += f" of {len(pages) - 1 + total_extra} jobs"
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        page = int(parse_qs(urlsplit(url).query)["pr"][0])
        requested.append(page)
        return reply(pages[page])

    async with fake_site(answer) as http:
        listing = await legacyicims.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == (
        ["15"] if starts_with_bad_rows else ["12", "15"]
    )
    assert listing.is_complete == (total_extra != 1)
    assert requested == list(range(len(requested)))


@pytest.mark.parametrize("repeat_bad_page", [False, True])
async def test_failure_after_an_unusable_page_keeps_the_listing_incomplete(
    repeat_bad_page: bool,
) -> None:
    bad = '<a href="/jobs/13/bad/job"></a>'

    def answer(method: str, url: str, **kwargs: object) -> Response:
        page = int(parse_qs(urlsplit(url).query)["pr"][0])
        if page == 0:
            return reply(f'<a href="{URL}">Engineer</a>')
        if page == 1 or repeat_bad_page:
            return reply(bad)
        return reply("Forbidden", 403)

    async with fake_site(answer) as http:
        listing = await legacyicims.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["12"]
    assert not listing.is_complete


async def test_lists_all_pages_with_a_neutral_client() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        assert kwargs["impersonate"] is None
        if "pr=0" in url:
            return reply(f'<a href="{URL}">Engineer</a><a href="/jobs/13/test/job"></a>')
        return reply('<div class="no-results">No jobs found</div>')

    async with fake_site(answer) as http:
        listing = await legacyicims.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["12"]
    assert listing.is_complete
    assert len(requested) == 2


async def test_reads_an_embedded_posting_in_another_country() -> None:
    html = """<script type="application/ld+json">{"@type":"JobPosting",
    "description":"<p>Build tools.</p>","datePosted":"2026-12-20",
    "jobLocation":{"address":{"addressLocality":"Limaton","addressCountry":"GB"}}}
    </script>"""

    def answer(method: str, url: str, **kwargs: object) -> Response:
        assert url == URL + "?in_iframe=1"
        assert kwargs["impersonate"] is None
        return reply(html)

    async with fake_site(answer) as http:
        posting = await legacyicims.fetcher.fetch_posting(BOARD, URL, "12", http)
    assert posting.description == "Build tools."
    assert posting.location == "Limaton, GB"
    assert posting.posted_at.day == 20


@pytest.mark.parametrize("status", [404, 410])
async def test_removed_postings_are_gone(status: int) -> None:
    async with fake_site(lambda *a, **k: reply("", status)) as http:
        with pytest.raises(JobGone):
            await legacyicims.fetcher.fetch_posting(BOARD, URL, "12", http)


@pytest.mark.parametrize("status", [200, 202, 405])
async def test_challenges_are_board_errors(status: int) -> None:
    async with fake_site(lambda *a, **k: reply("Verify your browser CAPTCHA", status)) as http:
        with pytest.raises(BoardError):
            await legacyicims.fetcher.list_jobs(BOARD, http)


async def test_repeated_pages_end_as_incomplete() -> None:
    async with fake_site(lambda *a, **k: reply(f'<a href="{URL}">Engineer</a>')) as http:
        listing = await legacyicims.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_cross_host_redirects_are_refused_before_the_destination_is_requested() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        response = reply("", 302)
        response.headers["Location"] = "https://other.example/jobs"
        return response

    async with fake_site(answer) as http:
        with pytest.raises(BoardError, match="leaves board host"):
            await legacyicims.fetcher.list_jobs(BOARD, http)
    assert len(requested) == 1


async def test_off_host_job_links_are_skipped_and_logged(caplog: pytest.LogCaptureFixture) -> None:
    html = f'<a href="{URL}">Engineer</a><a href="https://other.example/jobs/13/test/job">Other</a>'

    def answer(method: str, url: str, **kwargs: object) -> Response:
        return reply(html if "pr=0" in url else "No jobs found")

    async with fake_site(answer) as http:
        listing = await legacyicims.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["12"]
    assert "leaves board host" in caplog.text


async def test_a_site_removal_message_is_gone() -> None:
    async with fake_site(lambda *a, **k: reply("This job is no longer available")) as http:
        with pytest.raises(JobGone):
            await legacyicims.fetcher.fetch_posting(BOARD, URL, "12", http)


async def test_a_missing_link_is_logged_and_counted(caplog: pytest.LogCaptureFixture) -> None:
    html = (
        f'1-2 of 2 jobs <a href="{URL}">Engineer</a>'
        '<div class="iCIMS_JobListingRow">Missing link</div>'
    )
    async with fake_site(lambda *a, **k: reply(html)) as http:
        listing = await legacyicims.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert len(listing.jobs) == 1
    assert "missing job link" in caplog.text


@pytest.mark.parametrize("status", [200, 202, 405])
async def test_a_blocked_posting_is_not_gone(status: int) -> None:
    async with fake_site(lambda *a, **k: reply("Verify your browser", status)) as http:
        with pytest.raises(BoardError) as error:
            await legacyicims.fetcher.fetch_posting(BOARD, URL, "12", http)
    assert not isinstance(error.value, JobGone)


async def test_a_result_with_only_other_links_is_logged_and_counted(
    caplog: pytest.LogCaptureFixture,
) -> None:
    html = (
        f'1-2 of 2 jobs <a href="{URL}">Engineer</a>'
        '<div class="iCIMS_JobListingRow"><a href="/jobs/intro">Share</a></div>'
    )
    async with fake_site(lambda *a, **k: reply(html)) as http:
        listing = await legacyicims.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert "missing job link" in caplog.text
