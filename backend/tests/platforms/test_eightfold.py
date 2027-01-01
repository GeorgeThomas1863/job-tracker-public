from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from curl_cffi.requests.exceptions import Timeout
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers import http as http_module
from app.scrapers.base import Board, BoardError, JobGone, JobPosting
from app.scrapers.platforms import eightfold

BOARD = Board(Platform.eightfold, "example.com", "careers.example.com")
JOB_URL = "https://careers.example.com/careers/job/100"
DISABLED = {"message": "PCSX is not enabled for this user."}


@pytest.fixture(autouse=True)
def no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(eightfold, "REQUEST_DELAY", 0)
    monkeypatch.setattr(eightfold, "THROTTLE_DELAY", 0)
    monkeypatch.setattr(http_module, "RETRY_DELAYS", ())


async def test_every_page_and_every_country_is_listed() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        start = 110 if "start=10" in url else 100
        rows = positions(start, min(start + 9, 111))
        return reply({"data": {"positions": rows, "count": 12}})

    async with fake_site(answer) as http:
        listing = await eightfold.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 12
    assert listing.is_complete
    assert len(requested) == 2
    first = listing.jobs[0]
    assert (first.source_id, first.url, first.title) == ("100", JOB_URL, "Engineer & analyst")
    assert first.location == "Betaburg, Germany; Papaville, France"
    assert first.country_codes == ["DE"]
    assert first.is_remote
    assert first.posted_at == datetime(2026, 12, 20, tzinfo=UTC)
    assert first.description is None


async def test_a_bad_row_is_logged_and_counted_in_the_total(
    caplog: pytest.LogCaptureFixture,
) -> None:
    rows = positions(100, 101)
    rows[0]["name"] = ""
    async with fake_site(
        lambda *args, **kwargs: reply({"data": {"positions": rows, "count": 2}})
    ) as http:
        listing = await eightfold.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["101"]
    assert listing.is_complete
    assert "missing title" in caplog.text


async def test_repeated_pages_stop_without_claiming_a_complete_board() -> None:
    calls = []

    def answer(*args: object, **kwargs: object) -> Response:
        calls.append(args)
        return reply({"data": {"positions": positions(100, 109), "count": 30}})

    async with fake_site(answer) as http:
        listing = await eightfold.fetcher.list_jobs(BOARD, http)
    assert len(calls) == 2
    assert len(listing.jobs) == 10
    assert not listing.is_complete


async def test_repeated_bad_rows_cannot_fill_the_reported_total() -> None:
    rows = positions(100, 101)
    rows[0]["name"] = ""
    async with fake_site(
        lambda *args, **kwargs: reply({"data": {"positions": rows, "count": 3}})
    ) as http:
        listing = await eightfold.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["101"]
    assert not listing.is_complete


async def test_missing_total_requires_an_empty_page() -> None:
    pages = iter([positions(100, 100), positions(101, 101), []])
    async with fake_site(
        lambda *args, **kwargs: reply({"data": {"positions": next(pages)}})
    ) as http:
        listing = await eightfold.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 2
    assert listing.is_complete


async def test_the_older_api_is_detected_and_used_on_later_pages() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        if "/pcsx/" in url:
            return reply(DISABLED, 403)
        start = 110 if "start=10" in url else 100
        rows = positions(start, min(start + 9, 110))
        for row in rows:
            row["t_create"] = row.pop("postedTs")
            row["canonicalPositionUrl"] = row.pop("positionUrl")
        return reply({"positions": rows, "count": 11})

    async with fake_site(answer) as http:
        listing = await eightfold.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 11
    assert listing.is_complete
    assert len(requested) == 3
    assert "/apply/v2/jobs" in requested[-1]
    assert listing.jobs[0].posted_at == datetime(2026, 12, 20, tzinfo=UTC)


async def test_plain_text_throttling_retries_then_reports_an_error() -> None:
    replies = iter(
        [
            reply("Please try again later"),
            reply({"data": {"positions": positions(100, 100), "count": 1}}),
        ]
    )
    async with fake_site(lambda *args, **kwargs: next(replies)) as http:
        listing = await eightfold.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    async with fake_site(lambda *args, **kwargs: reply("Please try again later")) as http:
        with pytest.raises(BoardError, match="rate limited after retry"):
            await eightfold.fetcher.list_jobs(BOARD, http)


async def test_a_later_failed_page_keeps_jobs_but_is_incomplete() -> None:
    replies = iter(
        [reply({"data": {"positions": positions(100, 100), "count": 20}}), reply("blocked", 403)]
    )
    async with fake_site(lambda *args, **kwargs: next(replies)) as http:
        listing = await eightfold.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


@pytest.mark.parametrize("older", [False, True])
async def test_a_posting_is_read_from_either_api(older: bool) -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if older and "/pcsx/" in url:
            return reply(DISABLED, 403)
        detail = {
            "job_description" if older else "jobDescription": "<p>Build &amp; maintain.</p>",
            "locations": ["Betaburg, Germany"],
        }
        return reply(detail if older else {"data": detail})

    async with fake_site(answer) as http:
        posting = await eightfold.fetcher.fetch_posting(BOARD, JOB_URL, "100", http)
    assert posting.description == "Build & maintain."
    assert posting.location == "Betaburg, Germany"


@pytest.mark.parametrize("status", [404, 410])
async def test_only_a_removed_posting_is_gone(status: int) -> None:
    with pytest.raises(JobGone):
        await fetch_posting("", status)


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ("", 403),
        ("<html>Challenge</html>", 200),
        ({"data": {}}, 200),
        ("Please try again later", 200),
        ("", 302),
    ],
)
async def test_a_block_or_malformed_posting_is_not_gone(body: str | dict, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(body, status)
    assert not isinstance(error.value, JobGone)


async def test_a_timeout_is_a_board_error() -> None:
    def answer(*args: object, **kwargs: object) -> Response:
        raise Timeout("request timed out")

    async with fake_site(answer) as http:
        with pytest.raises(BoardError, match="timed out"):
            await eightfold.fetcher.fetch_posting(BOARD, JOB_URL, "100", http)


@pytest.mark.parametrize(
    "board",
    [
        Board(Platform.eightfold, "example.com/path", BOARD.host),
        Board(Platform.eightfold, "example.com", "example.com@other.com"),
    ],
)
async def test_invalid_board_addresses_are_refused_before_a_request(board: Board) -> None:
    def answer(*args: object, **kwargs: object) -> Response:
        pytest.fail("invalid board caused a request")

    async with fake_site(answer) as http:
        with pytest.raises(BoardError):
            await eightfold.fetcher.list_jobs(board, http)


async def test_links_cannot_leave_the_company_host() -> None:
    rows = positions(100, 101)
    rows[0]["positionUrl"] = "https://outside.example/job/100"
    async with fake_site(
        lambda *args, **kwargs: reply({"data": {"positions": rows, "count": 2}})
    ) as http:
        listing = await eightfold.fetcher.list_jobs(BOARD, http)
        with pytest.raises(BoardError):
            await eightfold.fetcher.fetch_posting(
                BOARD, "https://outside.example/job/100", "100", http
            )
    assert [job.source_id for job in listing.jobs] == ["101"]


async def fetch_posting(body: str | dict, status: int = 200) -> JobPosting:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        return await eightfold.fetcher.fetch_posting(BOARD, JOB_URL, "100", http)


def positions(first: int, last: int) -> list[dict]:
    result = []
    for number in range(first, last + 1):
        result.append(
            {
                "id": number,
                "name": "Engineer &amp; analyst",
                "positionUrl": f"/careers/job/{number}",
                "locations": ["Betaburg, Germany", "Papaville, France"],
                "country": "DE",
                "workLocationOption": "Remote",
                "postedTs": 1797724800,
            }
        )
    return result
