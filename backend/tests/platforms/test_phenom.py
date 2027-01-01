import json

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone
from app.scrapers.platforms import phenom

BOARD = Board(Platform.phenom, "global/en", "careers.example.com")
ROW = {
    "jobId": "R1",
    "jobSeqNo": "SEQ1",
    "title": "Engineer",
    "country": "Japan",
    "location": "Kiloton, Japan",
    "postedDate": "2026-12-20",
}
URL = "https://careers.example.com/global/en/job/SEQ1/engineer"


async def test_all_countries_and_pages_are_returned() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        number = 2 if "from=10" in url else 1
        return reply(
            state(
                {
                    "eagerLoadRefineSearch": {
                        "totalHits": 2,
                        "data": {"jobs": [{**ROW, "jobId": str(number)}]},
                    }
                }
            )
        )

    async with fake_site(answer) as http:
        listing = await phenom.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 2
    assert listing.is_complete
    assert "from=10&s=1" in requested[1]
    job = listing.jobs[0]
    assert job.country_codes == ["JP"]
    assert job.location == "Kiloton, Japan"
    assert job.url == URL
    assert job.posted_at.year == 2026
    assert job.is_remote is None


async def test_rows_without_titles_or_job_links_are_logged_and_counted(
    caplog: pytest.LogCaptureFixture,
) -> None:
    rows = [ROW, {"jobId": "bad", "title": "Missing link"}, {**ROW, "title": ""}]
    body = state({"eagerLoadRefineSearch": {"totalHits": 3, "data": {"jobs": rows}}})
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        listing = await phenom.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert listing.is_complete
    assert "Skipped" in caplog.text


async def test_a_repeated_page_cannot_finish_a_larger_board() -> None:
    body = state({"eagerLoadRefineSearch": {"totalHits": 30, "data": {"jobs": [ROW]}}})
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        listing = await phenom.fetcher.list_jobs(BOARD, http)
    assert not listing.is_complete


async def test_posting_state_balances_braces_and_keeps_full_text() -> None:
    body = state(
        {"jobDetail": {"data": {"job": {**ROW, "description": '<p>Quoted "}" and {nested}.</p>'}}}}
    )
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        posting = await phenom.fetcher.fetch_posting(BOARD, URL, "R1", http)
    assert posting.description == 'Quoted "}" and {nested}.'
    assert posting.location == "Kiloton, Japan"
    assert posting.posted_at.year == 2026


@pytest.mark.parametrize("status", [404, 410])
async def test_removed_postings_are_gone(status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply("", status)) as http:
        with pytest.raises(JobGone):
            await phenom.fetcher.fetch_posting(BOARD, URL, "R1", http)


@pytest.mark.parametrize(
    ("body", "status"),
    [("blocked", 403), ("<html>Challenge</html>", 200), ('phApp.ddo = {"jobDetail":', 200)],
)
async def test_blocks_and_malformed_state_are_not_removals(body: str, status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        with pytest.raises(BoardError) as error:
            await phenom.fetcher.fetch_posting(BOARD, URL, "R1", http)
    assert not isinstance(error.value, JobGone)


async def test_postings_cannot_request_another_host() -> None:
    async with fake_site(lambda *args, **kwargs: pytest.fail("unexpected request")) as http:
        with pytest.raises(BoardError):
            await phenom.fetcher.fetch_posting(BOARD, "https://evil.example/job/1", "R1", http)


async def test_invalid_locales_fail_before_requesting() -> None:
    async with fake_site(lambda *args, **kwargs: pytest.fail("unexpected request")) as http:
        with pytest.raises(BoardError):
            await phenom.fetcher.list_jobs(Board(Platform.phenom, "../en", BOARD.host), http)


def state(data: dict) -> str:
    return f"<script>phApp.ddo = {json.dumps(data)};after({{}});</script>"


async def test_string_multi_locations_do_not_discard_valid_jobs() -> None:
    row = {**ROW, "multi_location": ["Kiloton, Japan"], "remote": True}
    body = state({"eagerLoadRefineSearch": {"totalHits": 1, "data": {"jobs": [row]}}})
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        listing = await phenom.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert listing.jobs[0].country_codes == ["JP"]
    assert listing.jobs[0].is_remote


async def test_repeated_unusable_rows_cannot_make_the_listing_complete() -> None:
    body = state(
        {"eagerLoadRefineSearch": {"totalHits": 3, "data": {"jobs": [ROW, {"jobId": "bad"}]}}}
    )
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        listing = await phenom.fetcher.list_jobs(BOARD, http)
    assert not listing.is_complete


async def test_a_later_block_preserves_jobs_but_marks_the_listing_incomplete() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if "from=0" in url:
            return reply(
                state({"eagerLoadRefineSearch": {"totalHits": 20, "data": {"jobs": [ROW]}}})
            )
        return reply("<html>Challenge</html>")

    async with fake_site(answer) as http:
        listing = await phenom.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_blocked_listing_is_an_error() -> None:
    async with fake_site(lambda *args, **kwargs: reply("<html>Challenge</html>")) as http:
        with pytest.raises(BoardError):
            await phenom.fetcher.list_jobs(BOARD, http)


@pytest.mark.parametrize("bad_pages", [(0,), (1,), (2,), (0, 1)])
async def test_unusable_pages_do_not_hide_later_jobs(bad_pages: tuple[int, ...]) -> None:
    offsets = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        offset = int(url.split("from=")[1].split("&")[0])
        offsets.append(offset)
        number = offset // phenom.PAGE_SIZE
        row = {"jobId": f"bad-{number}"} if number in bad_pages else {**ROW, "jobId": str(number)}
        return reply(state({"eagerLoadRefineSearch": {"totalHits": 3, "data": {"jobs": [row]}}}))

    async with fake_site(answer) as http:
        listing = await phenom.fetcher.list_jobs(BOARD, http)
    assert offsets == [0, 10, 20]
    assert [job.source_id for job in listing.jobs] == [
        str(n) for n in range(3) if n not in bad_pages
    ]
    assert listing.is_complete


async def test_pay_is_read_from_the_posting_page() -> None:
    body = state(
        {"jobDetail": {"data": {"job": {**ROW, "description": "Build.", "payRate": "35.77"}}}}
    )
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        posting = await phenom.fetcher.fetch_posting(BOARD, URL, "R1", http)
    assert posting.salary == "Pay rate: 35.77"
