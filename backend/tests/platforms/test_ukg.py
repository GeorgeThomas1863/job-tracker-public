import json

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone
from app.scrapers.platforms import ukg

BOARD = Board(Platform.ukg, "ACME/11111111-2222-3333-4444-555555555555", "recruiting2.ultipro.com")
ROW = {
    "Id": "job-1",
    "Title": "Engineer",
    "PostedDate": "2026-12-20",
    "JobLocationType": 2,
    "Locations": [
        {"Address": {"City": "Torville", "State": {"Code": "ON"}, "Country": {"Code": "CA"}}}
    ],
}


async def test_every_page_uses_the_actual_number_of_rows_served() -> None:
    offsets = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        offset = kwargs["json"]["opportunitySearch"]["Skip"]
        offsets.append(offset)
        return reply({"opportunities": [{**ROW, "Id": str(offset)}], "totalCount": 2})

    async with fake_site(answer) as http:
        listing = await ukg.fetcher.list_jobs(BOARD, http)
    assert offsets == [0, 1]
    assert listing.is_complete
    assert len(listing.jobs) == 2
    job = listing.jobs[0]
    assert job.title == "Engineer"
    assert job.location == "Torville, ON"
    assert job.country_codes == ["CA"]
    assert job.is_remote
    assert job.posted_at.year == 2026
    assert job.url.startswith("https://recruiting2.ultipro.com/ACME/JobBoard/")


async def test_bad_rows_are_logged_and_count_toward_the_reported_total(
    caplog: pytest.LogCaptureFixture,
) -> None:
    body = {"opportunities": [ROW, {"Id": "bad"}], "totalCount": 2}
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        listing = await ukg.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert listing.is_complete
    assert "missing title" in caplog.text


async def test_repeated_pages_stop_with_an_incomplete_listing() -> None:
    async with fake_site(
        lambda *args, **kwargs: reply({"opportunities": [ROW], "totalCount": 9})
    ) as http:
        listing = await ukg.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_posting_json_handles_nested_objects_and_braces_in_strings() -> None:
    detail = {
        **ROW,
        "Description": '<p>Use "quotes }" and {braces}.</p>',
        "Metadata": {"nested": {}},
    }
    body = f"<script>CandidateOpportunityDetail({json.dumps(detail)});after();</script>"
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        posting = await ukg.fetcher.fetch_posting(BOARD, "ignored", "job-1", http)
    assert posting.description == 'Use "quotes }" and {braces}.'
    assert posting.location == "Torville, ON"
    assert posting.posted_at.year == 2026


@pytest.mark.parametrize("status", [404, 410])
async def test_removed_postings_are_gone(status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply("", status)) as http:
        with pytest.raises(JobGone):
            await ukg.fetcher.fetch_posting(BOARD, "ignored", "job-1", http)


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ("blocked", 403),
        ("<html>Challenge</html>", 200),
        ('CandidateOpportunityDetail({"Description":', 200),
    ],
)
async def test_blocks_and_truncated_postings_are_errors(body: str, status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        with pytest.raises(BoardError) as error:
            await ukg.fetcher.fetch_posting(BOARD, "ignored", "job-1", http)
    assert not isinstance(error.value, JobGone)


@pytest.mark.parametrize("host", ["recruiting.ultipro.ca", "tenant.rec.pro.ukg.net"])
async def test_regional_hosts_are_supported(host: str) -> None:
    async with fake_site(
        lambda *args, **kwargs: reply({"opportunities": [ROW], "totalCount": 1})
    ) as http:
        listing = await ukg.fetcher.list_jobs(Board(Platform.ukg, BOARD.board_id, host), http)
    assert listing.jobs[0].url.startswith(f"https://{host}/")


@pytest.mark.parametrize(
    ("board_id", "host"), [(BOARD.board_id, "evil.example"), ("../bad", BOARD.host)]
)
async def test_invalid_board_addresses_fail_before_requesting(board_id: str, host: str) -> None:
    async with fake_site(lambda *args, **kwargs: pytest.fail("unexpected request")) as http:
        with pytest.raises(BoardError):
            await ukg.fetcher.list_jobs(Board(Platform.ukg, board_id, host), http)


async def test_a_redirect_is_refused_before_leaving_the_platform() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        assert kwargs["allow_redirects"] is False
        response = reply("", 302)
        response.headers["Location"] = "https://evil.example/"
        return response

    async with fake_site(answer) as http:
        with pytest.raises(BoardError, match="redirected"):
            await ukg.fetcher.list_jobs(BOARD, http)
    assert len(requested) == 1


async def test_repeated_unusable_rows_cannot_make_the_listing_complete() -> None:
    body = {"opportunities": [ROW, {"Id": "bad"}], "totalCount": 3}
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        listing = await ukg.fetcher.list_jobs(BOARD, http)
    assert not listing.is_complete


async def test_blocked_listing_is_an_error() -> None:
    async with fake_site(lambda *args, **kwargs: reply("<html>Challenge</html>")) as http:
        with pytest.raises(BoardError):
            await ukg.fetcher.list_jobs(BOARD, http)


@pytest.mark.parametrize("bad_pages", [(0,), (1,), (2,), (0, 1)])
async def test_unusable_pages_do_not_hide_later_jobs(bad_pages: tuple[int, ...]) -> None:
    offsets = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        offset = kwargs["json"]["opportunitySearch"]["Skip"]
        offsets.append(offset)
        row = {"Id": f"bad-{offset}"} if offset in bad_pages else {**ROW, "Id": str(offset)}
        return reply({"opportunities": [row], "totalCount": 3})

    async with fake_site(answer) as http:
        listing = await ukg.fetcher.list_jobs(BOARD, http)
    assert offsets == [0, 1, 2]
    assert [job.source_id for job in listing.jobs] == [
        str(n) for n in range(3) if n not in bad_pages
    ]
    assert listing.is_complete


async def test_pay_is_read_from_the_posting_page() -> None:
    detail = {
        "Description": "Build.",
        "CompensationAnnualMinimum": 90000,
        "CompensationAnnualMaximum": 99000,
        "CompensationCurrencyCode": "USD",
    }
    body = f"<script>CandidateOpportunityDetail({json.dumps(detail)});</script>"
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        posting = await ukg.fetcher.fetch_posting(BOARD, "ignored", "job-1", http)
    assert posting.salary == "$90,000 - $99,000 USD (annual)"
