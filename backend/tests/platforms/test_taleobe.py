from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting
from app.scrapers.platforms import taleobe

BOARD = Board(Platform.taleobe, "ACME/47", "phe.tbe.taleo.net/phe02")
CAREERS = "https://phe.tbe.taleo.net/phe02/ats/careers/v2"
SEARCH = f"{CAREERS}/searchResults?org=ACME&cws=47"
JOB_URL = f"{CAREERS}/viewRequisition?org=ACME&cws=47&rid=15"
NEXT_LINK = 'class="jscroll-next"'


@pytest.fixture(autouse=True)
def no_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(taleobe, "PAGE_DELAY", 0)


async def test_pages_are_followed_until_no_next_link_remains() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        return reply(first_page() if url == SEARCH else last_page())

    listing = await list_jobs(answer)
    assert requested == [SEARCH, f"{SEARCH}&rowFrom=10"]
    assert [job.source_id for job in listing.jobs] == ["15", "16", "25", "26"]
    assert listing.is_complete
    job = listing.jobs[0]
    assert (job.url, job.title, job.location) == (JOB_URL, 'Engineer "I"', "US-MO-Independence")


async def test_without_a_location_column_no_location_is_guessed() -> None:
    page = last_page().replace("<option>Location</option>", "")
    listing = await list_jobs(lambda *args, **kwargs: reply(page))
    assert listing.jobs[0].location is None


async def test_a_job_sent_twice_leaves_the_listing_incomplete() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        repeated = last_page().replace("rid=25", "rid=15")
        return reply(first_page() if url == SEARCH else repeated)

    listing = await list_jobs(answer)
    assert not listing.is_complete


async def test_a_row_without_a_job_number_is_skipped() -> None:
    page = last_page().replace("rid=25", "rid=")
    listing = await list_jobs(lambda *args, **kwargs: reply(page))
    assert [job.source_id for job in listing.jobs] == ["26"]


async def test_a_later_page_without_jobs_leaves_the_listing_incomplete() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        return reply(first_page() if url == SEARCH else "<p>Session ended</p>")

    listing = await list_jobs(answer)
    assert len(listing.jobs) == 2
    assert not listing.is_complete


@pytest.mark.parametrize(("body", "status"), [("<p>Sorry</p>", 200), ("", 403), ("", 302)])
async def test_a_blocked_job_list_is_an_error(body: str, status: int) -> None:
    with pytest.raises(BoardError):
        await list_jobs(lambda *args, **kwargs: reply(body, status))


@pytest.mark.parametrize(
    "board",
    [
        Board(Platform.taleobe, "ACME/47", "evil.example.com/phe02"),
        Board(Platform.taleobe, "ACME/47", "phe.tbe.taleo.net"),
        Board(Platform.taleobe, "ACME/47", "phe.tbe.taleo.net/phe02/../x"),
        Board(Platform.taleobe, "ACME", "phe.tbe.taleo.net/phe02"),
        Board(Platform.taleobe, "ACME/47&x=1", "phe.tbe.taleo.net/phe02"),
    ],
)
async def test_a_malformed_board_is_refused(board: Board) -> None:
    async with fake_site(lambda *args, **kwargs: pytest.fail("requested")) as http:
        with pytest.raises(BoardError):
            await taleobe.fetcher.list_jobs(board, http)


async def test_a_posting_is_read_from_its_embedded_job() -> None:
    posting = await fetch_posting(sample("taleobe_posting.html"))
    assert posting.description == "Make parts."
    assert posting.location == "Independence, US-MO, US"
    assert posting.posted_at == datetime(2026, 10, 28, tzinfo=UTC)


@pytest.mark.parametrize(
    ("body", "status"),
    [("<p>This job has moved or is no longer available.</p>", 200), ("", 404), ("", 410)],
)
async def test_a_removed_posting_is_gone(body: str, status: int) -> None:
    with pytest.raises(JobGone):
        await fetch_posting(body, status)


@pytest.mark.parametrize(("body", "status"), [("", 403), ("<p>Sorry</p>", 200)])
async def test_a_block_is_not_mistaken_for_removal(body: str, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(body, status)
    assert not isinstance(error.value, JobGone)


async def list_jobs(answer: object) -> BoardListing:
    async with fake_site(answer) as http:
        return await taleobe.fetcher.list_jobs(BOARD, http)


async def fetch_posting(body: str, status: int = 200) -> JobPosting:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        return await taleobe.fetcher.fetch_posting(BOARD, JOB_URL, "15", http)


def first_page() -> str:
    return sample("taleobe_list.html")


def last_page() -> str:
    page = first_page().replace("rid=15", "rid=25").replace("rid=16", "rid=26")
    return page.replace(NEXT_LINK, "")


async def test_no_answer_reaches_the_cookie_jar_other_boards_share() -> None:
    cookies_discarded = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        cookies_discarded.append(kwargs.get("discard_cookies"))
        return reply(last_page() if "Results" in url else sample("taleobe_posting.html"))

    await list_jobs(answer)
    async with fake_site(answer) as http:
        await taleobe.fetcher.fetch_posting(BOARD, JOB_URL, "15", http)
    assert cookies_discarded == [True, True]
