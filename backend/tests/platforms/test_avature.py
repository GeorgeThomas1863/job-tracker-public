import json
from urllib.parse import parse_qs, urlsplit

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone
from app.scrapers.platforms import avature

BOARD = Board(Platform.avature, "https://acme.avature.net/careers")
URL = BOARD.board_id + "/JobDetail/Engineer/12"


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
            '<a href="/careers/JobDetail/Bad/13"></a>',
            '<a href="/careers/JobDetail/Bad/14"></a>',
            '<a href="/careers/JobDetail/Later/15">Later engineer</a>',
            "No jobs found",
        ]
    )
    if total_extra is not None:
        pages[bad_page] += f" of {len(pages) - 1 + total_extra} results"
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        offset = int(parse_qs(urlsplit(url).query)["jobOffset"][0])
        requested.append(offset)
        return reply(pages[offset])

    async with fake_site(answer) as http:
        listing = await avature.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == (
        ["15"] if starts_with_bad_rows else ["12", "15"]
    )
    assert listing.is_complete == (total_extra != 1)
    assert requested == list(range(len(requested)))


@pytest.mark.parametrize("repeat_bad_page", [False, True])
async def test_failure_after_an_unusable_page_keeps_the_listing_incomplete(
    repeat_bad_page: bool,
) -> None:
    bad = '<a href="/careers/JobDetail/Bad/13"></a>'

    def answer(method: str, url: str, **kwargs: object) -> Response:
        offset = int(parse_qs(urlsplit(url).query)["jobOffset"][0])
        if offset == 0:
            return reply(f'<a href="{URL}">Engineer</a>')
        if offset == 1 or repeat_bad_page:
            return reply(bad)
        return reply("Forbidden", 403)

    async with fake_site(answer) as http:
        listing = await avature.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["12"]
    assert not listing.is_complete


async def test_portal_unusable_pages_do_not_hide_later_jobs() -> None:
    props = {"widgetId": "searchJobsList", "uuid": "u1", "links": {}}
    shell = f"<link href=\"/portal/13/css/a.css\"><list data-props='{json.dumps(props)}'></list>"

    def answer(method: str, url: str, **kwargs: object) -> Response:
        if "SearchJobs" in url:
            return reply(shell)
        offset = int(parse_qs(urlsplit(url).query)["offset"][0])
        if offset == 3:
            return reply({"results": []})
        title = "" if offset == 1 else f"Engineer {offset}"
        return reply(
            {
                "results": [
                    {
                        "id": offset + 12,
                        "fields": {
                            "nameWithoutLink": {"stringValue": title},
                        },
                    }
                ]
            }
        )

    async with fake_site(answer) as http:
        listing = await avature.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["12", "14"]
    assert listing.is_complete


async def test_lists_pages_and_skips_bad_rows() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if "jobOffset=0" in url:
            return reply(f'<a href="{URL}">Engineer</a><a href="/careers/JobDetail/Bad/13"></a>')
        assert "jobOffset=2" in url
        return reply('<div class="no-results">No jobs found</div>')

    async with fake_site(answer) as http:
        listing = await avature.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["12"]
    assert listing.is_complete


async def test_reads_all_description_sections_and_labeled_fields() -> None:
    html = """<article class="article--details"><p>Build tools.</p></article>
    <article class="article--details"><p>Test tools.</p></article>
    <div class="article__content__view__field__label">Locations</div>
    <div class="article__content__view__field__value">Limaton, UK</div>
    <div class="article__content__view__field__label">Posting Date</div>
    <div class="article__content__view__field__value">12/20/2026</div>"""
    async with fake_site(lambda *a, **k: reply(html)) as http:
        posting = await avature.fetcher.fetch_posting(BOARD, URL, "12", http)
    assert posting.description == "Build tools.\n\nTest tools."
    assert posting.location == "Limaton, UK"
    assert posting.posted_at.day == 20


async def test_a_real_description_can_mention_captcha() -> None:
    html = '<title>Engineer</title><article class="article--details">Build CAPTCHA tools.</article>'
    async with fake_site(lambda *a, **k: reply(html)) as http:
        posting = await avature.fetcher.fetch_posting(BOARD, URL, "12", http)
    assert posting.description == "Build CAPTCHA tools."


@pytest.mark.parametrize("status", [404, 410])
async def test_removed_postings_are_gone(status: int) -> None:
    async with fake_site(lambda *a, **k: reply("", status)) as http:
        with pytest.raises(JobGone):
            await avature.fetcher.fetch_posting(BOARD, URL, "12", http)


@pytest.mark.parametrize("status", [200, 202, 403])
async def test_blocked_boards_are_errors(status: int) -> None:
    async with fake_site(lambda *a, **k: reply("Verify your browser", status)) as http:
        with pytest.raises(BoardError):
            await avature.fetcher.list_jobs(BOARD, http)


@pytest.mark.parametrize("query_id", [False, True])
async def test_marketplace_fallback_keeps_job_ids_and_ignores_duplicate_links(
    query_id: bool,
) -> None:
    url = BOARD.board_id + ("/JobDetail?jobId=12" if query_id else "/JobDetail/Driver/12")
    requested = []

    def answer(method: str, address: str, **kwargs: object) -> Response:
        requested.append(address)
        if "/SearchJobs/" in address:
            return reply("", 404)
        if "jobOffset=0" in address:
            return reply(
                f'<h3><a data-au="ag-a-10" href="{url}">Driver</a></h3>'
                f'<a href="{url}">View Full Job Description</a>'
            )
        assert "jobOffset=1" in address
        return reply("No jobs found")

    async with fake_site(answer) as http:
        listing = await avature.fetcher.list_jobs(BOARD, http)
    assert [(job.source_id, job.title, job.url) for job in listing.jobs] == [("12", "Driver", url)]
    assert listing.is_complete
    assert len(requested) == 3


async def test_folder_boards_use_folder_offsets() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if "jobOffset=0" in url:
            return reply('<a href="/careers/FolderDetail/Engineer/12">Engineer</a>')
        assert "folderOffset=1" in url
        assert "folderRecordsPerPage=20" in url
        return reply("No results")

    async with fake_site(answer) as http:
        listing = await avature.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete


async def test_repeated_pages_with_a_reported_total_are_incomplete() -> None:
    body = f'1-1 of 9 results <a href="{URL}">Engineer</a>'
    async with fake_site(lambda *a, **k: reply(body)) as http:
        listing = await avature.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_repeated_bad_rows_do_not_inflate_the_count_to_the_reported_total() -> None:
    body = f'1-2 of 3 results <a href="{URL}">Engineer</a><a href="/careers/JobDetail/Bad/13"></a>'
    async with fake_site(lambda *a, **k: reply(body)) as http:
        listing = await avature.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_a_missing_link_is_logged_and_counted(caplog: pytest.LogCaptureFixture) -> None:
    body = (
        f'1-2 of 2 results <a href="{URL}">Engineer</a>'
        '<article class="article--result"><h3>Missing link</h3></article>'
    )
    async with fake_site(lambda *a, **k: reply(body)) as http:
        listing = await avature.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert len(listing.jobs) == 1
    assert "missing job link" in caplog.text


@pytest.mark.parametrize("status", [200, 202, 403])
async def test_a_blocked_posting_is_not_gone(status: int) -> None:
    async with fake_site(lambda *a, **k: reply("Verify your browser", status)) as http:
        with pytest.raises(BoardError) as error:
            await avature.fetcher.fetch_posting(BOARD, URL, "12", http)
    assert not isinstance(error.value, JobGone)


async def test_a_site_removal_message_is_gone() -> None:
    async with fake_site(lambda *a, **k: reply("This position is no longer available")) as http:
        with pytest.raises(JobGone):
            await avature.fetcher.fetch_posting(BOARD, URL, "12", http)


async def test_synopsys_listing_dates_keep_the_site_date() -> None:
    body = (
        f'<article><a href="{URL}?businessTitle=Engineer">Engineer</a>'
        '<span class="list-item-posted">Posted 17-Dec-2026</span></article>1-1 of 1 results'
    )
    async with fake_site(lambda *a, **k: reply(body)) as http:
        listing = await avature.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert listing.jobs[0].posted_at.isoformat() == "2026-12-17T00:00:00+00:00"
    assert listing.jobs[0].url == URL


async def test_synopsys_dates_and_country_fields_are_read_without_guessing() -> None:
    html = """<article class="article--details">
    <div class="article__content__view__field__label">Country</div>
    <div class="article__content__view__field__value">Sri Lanka</div>
    <div class="article__content__view__field__label">City</div>
    <div class="article__content__view__field__value">Collinton</div>
    <div class="article__content__view__field__label">Date Posted</div>
    <div class="article__content__view__field__value">17-Dec-2026</div>
    <p>Build chips.</p></article>"""
    async with fake_site(lambda *a, **k: reply(html)) as http:
        posting = await avature.fetcher.fetch_posting(BOARD, URL, "12", http)
    assert posting.location == "Collinton, Sri Lanka"
    assert posting.posted_at.isoformat() == "2026-12-17T00:00:00+00:00"


async def test_portal_widgets_list_all_rows_with_their_stable_ids() -> None:
    props = {"widgetId": "searchJobsList", "uuid": "u1", "links": {}}
    shell = f"<link href=\"/portal/13/css/a.css\"><list data-props='{json.dumps(props)}'></list>"

    def answer(method: str, url: str, **kwargs: object) -> Response:
        if "SearchJobs" in url:
            return reply(shell)
        assert "/13/_portalList?" in url
        if "offset=0&" in url:
            return reply(
                {
                    "results": [
                        {
                            "id": 12,
                            "fields": {
                                "nameWithoutLink": {"stringValue": "Engineer"},
                                "postedDate": {"stringValue": "2026-12-20"},
                            },
                        }
                    ]
                }
            )
        assert "offset=1&" in url
        return reply({"results": []})

    async with fake_site(answer) as http:
        listing = await avature.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert listing.jobs[0].url == BOARD.board_id + "/JobDetail/12"
    assert listing.jobs[0].posted_at.day == 20


@pytest.mark.parametrize(
    "board_id",
    [
        "http://acme.avature.net/careers",
        "https://x@acme.net/careers",
        "https://acme.net:bad/careers",
        "https://acme.net/a?b=1",
    ],
)
async def test_invalid_board_addresses_make_no_request(board_id: str) -> None:
    def answer(*args: object, **kwargs: object) -> Response:
        pytest.fail("Invalid board made a request")

    async with fake_site(answer) as http:
        with pytest.raises(BoardError):
            await avature.fetcher.list_jobs(Board(Platform.avature, board_id), http)


async def test_a_result_with_only_other_links_is_logged_and_counted(
    caplog: pytest.LogCaptureFixture,
) -> None:
    body = (
        f'1-2 of 2 results <a href="{URL}">Engineer</a>'
        '<article class="article--result"><a href="/careers/Share">Share</a></article>'
    )
    async with fake_site(lambda *a, **k: reply(body)) as http:
        listing = await avature.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert "missing job link" in caplog.text


async def test_pay_is_read_from_the_posting_page() -> None:
    html = """<article class="article--details"><p>Build tools.</p></article>
    <div class="article__content__view__field__label">Pay Range</div>
    <div class="article__content__view__field__value">$100,000 - $120,000</div>"""
    async with fake_site(lambda *a, **k: reply(html)) as http:
        posting = await avature.fetcher.fetch_posting(BOARD, URL, "12", http)
    assert posting.salary == "$100,000 - $120,000"
