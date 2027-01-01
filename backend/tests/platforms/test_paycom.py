import json
from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting
from app.scrapers.platforms import paycom

KEY = "0123456789ABCDEF0123456789ABCDEF"
HOST = "phx.us-west.paycomonline.net"
BOARD = Board(Platform.paycom, KEY, HOST)
PORTAL = f"https://{HOST}/v4/ats/web.php/portal/{KEY}"
API = "https://portal-applicant-tracking.us-west.paycomonline.net/api/ats"


async def test_every_page_is_listed_with_the_session_the_career_page_holds() -> None:
    searches = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        if url == f"{PORTAL}/career-page":
            return reply(sample("paycom_career.html"), url=url)
        assert (method, url) == ("POST", f"{API}/job-posting-previews/search")
        assert kwargs["headers"]["Authorization"] == "Bearer aaaa.bbbb.cccc"
        searches.append(kwargs["json"]["skip"])
        first = kwargs["json"]["skip"] + 1
        return reply(search_page(previews(first, min(first + 39, 45)), 45))

    listing = await list_jobs(answer)
    assert len(listing.jobs) == 45
    assert listing.is_complete
    assert searches == [0, 40]
    job = listing.jobs[0]
    assert (job.source_id, job.url) == ("1", f"{PORTAL}/jobs/1")
    assert job.location == "Sierraton, NV; Alphaton, TX"
    assert job.is_remote


@pytest.mark.parametrize(
    ("remote_type", "is_remote"), [("Hybrid", False), ("Fully Remote", True), ("", None)]
)
async def test_the_work_mode_comes_from_the_sites_own_field(
    remote_type: str, is_remote: bool | None
) -> None:
    rows = previews(1, 1)
    rows[0]["remoteType"] = remote_type
    listing = await list_jobs(board_with(rows))
    assert listing.jobs[0].is_remote is is_remote


async def test_a_row_without_a_title_is_skipped() -> None:
    rows = previews(1, 2)
    del rows[0]["jobTitle"]
    listing = await list_jobs(board_with(rows))
    assert [job.source_id for job in listing.jobs] == ["2"]


async def test_a_board_without_postings_is_empty_and_not_complete() -> None:
    gone = f"{PORTAL}/Jobs/JobsNotExist/jobsNotExist"
    listing = await list_jobs(lambda *args, **kwargs: reply("<p>None</p>", url=gone))
    assert listing == BoardListing()


@pytest.mark.parametrize(
    ("body", "status"),
    [("Job board does not exist or is unavailable at this time.", 200), ("", 403), ("", 404)],
)
async def test_a_career_page_without_a_session_is_an_error(body: str, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await list_jobs(lambda *args, **kwargs: reply(body, status))
    assert not isinstance(error.value, JobGone)


@pytest.mark.parametrize(
    "board",
    [Board(Platform.paycom, "../x"), Board(Platform.paycom, KEY, "evil.example.com")],
)
async def test_a_board_outside_paycom_is_refused(board: Board) -> None:
    async with fake_site(lambda *args, **kwargs: pytest.fail("requested")) as http:
        with pytest.raises(BoardError):
            await paycom.fetcher.list_jobs(board, http)


async def test_a_posting_joins_the_description_and_qualifications() -> None:
    posting = await fetch_posting(json.loads(sample("paycom_posting.json")))
    assert posting.description == "Build games.\n\nFive years of C++."
    assert posting.location == "Sierraton Studio - Sierraton, NV 00019; Remote - Alphaton, TX 00011"
    assert posting.salary == "$85,000.00 - $95,000.00 Salary/year"
    assert posting.posted_at == datetime(2026, 12, 20, tzinfo=UTC)


async def test_a_removed_posting_is_gone() -> None:
    with pytest.raises(JobGone):
        await fetch_posting(["Active job posting not found"], 404)


@pytest.mark.parametrize("status", [401, 403])
async def test_a_refused_posting_is_not_mistaken_for_removal(status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting("", status)
    assert not isinstance(error.value, JobGone)


async def list_jobs(answer: object) -> BoardListing:
    async with fake_site(answer) as http:
        return await paycom.fetcher.list_jobs(BOARD, http)


async def fetch_posting(body: object, status: int = 200) -> JobPosting:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if url == f"{PORTAL}/career-page":
            return reply(sample("paycom_career.html"), url=url)
        assert url == f"{API}/job-postings/101"
        return reply(body if isinstance(body, str) else json.dumps(body), status)

    async with fake_site(answer) as http:
        return await paycom.fetcher.fetch_posting(BOARD, f"{PORTAL}/jobs/101", "101", http)


def board_with(rows: list[dict]) -> object:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if method == "GET":
            return reply(sample("paycom_career.html"), url=url)
        return reply(search_page(rows, len(rows)))

    return answer


def search_page(rows: list[dict], total: int) -> dict:
    return {"jobPostingPreviews": rows, "jobPostingPreviewsCount": total}


def previews(first: int, last: int) -> list[dict]:
    result = []
    for number in range(first, last + 1):
        result.append(
            {
                "jobId": number,
                "jobTitle": f"Developer {number}",
                "locations": "Sierraton, NV; Alphaton, TX",
                "remoteType": "Fully Remote",
                "postedOn": "",
            }
        )
    return result


async def test_no_answer_reaches_the_cookie_jar_other_boards_share() -> None:
    cookies_discarded = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        cookies_discarded.append(kwargs.get("discard_cookies"))
        if method == "GET":
            return reply(sample("paycom_career.html"), url=url)
        return reply(search_page(previews(1, 1), 1))

    await list_jobs(answer)
    assert cookies_discarded == [True, True]


async def test_the_session_token_never_goes_to_a_lookalike_host() -> None:
    career = sample("paycom_career.html").replace(
        ".us-west.paycomonline.net", ".evilpaycomonline.net"
    )
    with pytest.raises(BoardError):
        await list_jobs(lambda method, url, **kwargs: reply(career, url=url))
