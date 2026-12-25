import asyncio
from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Headers, Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing
from app.scrapers.platforms import dayforce

HOST = "jobs.dayforcehcm.com"
BOARD = Board(Platform.dayforce, "acme/CANDIDATEPORTAL", HOST)


async def test_a_posting_is_read_from_the_listing() -> None:
    listing = await list_jobs(Site(sample("dayforce_listing.json")))
    assert listing.is_complete
    remote, office = listing.jobs
    assert remote.source_id == "5894"
    assert remote.url == f"https://{HOST}/en-US/acme/CANDIDATEPORTAL/jobs/5894"
    assert remote.description == "About us — security.\nPay: $90,000 - $110,000"
    assert remote.salary == "$90,000 - $110,000"
    assert remote.is_remote
    assert remote.location == "British Columbia, Canada"
    assert remote.country_codes == ["CA"]
    assert remote.posted_at == datetime(2026, 12, 22, 5, tzinfo=UTC)
    assert office.location == "Aberdeen, NC, US"
    assert office.is_remote is None


async def test_every_page_is_listed_with_one_token() -> None:
    site = Site(*(page(range(start, min(start + 25, 30)), 30) for start in (0, 25)))
    listing = await list_jobs(site)
    assert len(listing.jobs) == 30
    assert listing.is_complete
    assert site.starts == [0, 25]
    assert site.tokens_given == 1


async def test_boards_read_together_keep_their_own_tokens() -> None:
    site = Site(page(range(25), 30), page(range(25, 30), 30))
    other = Board(Platform.dayforce, "other/CANDIDATEPORTAL", HOST)
    async with fake_site(site.answer) as http:
        listings = await asyncio.gather(
            dayforce.fetcher.list_jobs(BOARD, http), dayforce.fetcher.list_jobs(other, http)
        )
    assert [listing.is_complete for listing in listings] == [True, True]
    assert site.tokens_given == 2


async def test_a_row_without_a_title_leaves_the_rest_listed() -> None:
    body = page(range(2), 2)
    del body["jobPostings"][0]["jobTitle"]
    listing = await list_jobs(Site(body))
    assert [job.source_id for job in listing.jobs] == ["1"]


@pytest.mark.parametrize(("body", "status"), [("Forbidden", 403), ("<html></html>", 200)])
async def test_a_blocked_search_is_an_error(body: str, status: int) -> None:
    with pytest.raises(BoardError):
        await list_jobs(Site(body, status=status))


@pytest.mark.parametrize(
    "board",
    [
        Board(Platform.dayforce, "acme", HOST),
        Board(Platform.dayforce, "acme/../x", HOST),
        Board(Platform.dayforce, "acme/CANDIDATEPORTAL", "example.com"),
    ],
)
async def test_a_wrong_board_id_or_host_is_refused(board: Board) -> None:
    with pytest.raises(BoardError):
        await list_jobs(Site(page(range(1), 1)), board)


class Site:
    """Accepts a search only beside the cookie that came with its token."""

    def __init__(self, *pages: str | dict, status: int = 200) -> None:
        self.pages = pages
        self.status = status
        self.starts: list[int] = []
        self.tokens_given = 0

    def answer(self, method: str, url: str, **kwargs: object) -> Response:
        # The shared cookie jar must stay empty of Dayforce cookies.
        assert kwargs["discard_cookies"]
        if url.endswith("/api/auth/csrf"):
            return self._give_token()
        token = kwargs["headers"]["x-csrf-token"]
        assert kwargs["headers"]["Cookie"] == f"__Host-next-auth.csrf-token={token}%7Chash"
        start = kwargs["json"]["paginationStart"]
        self.starts.append(start)
        return reply(self.pages[start // 25], self.status)

    def _give_token(self) -> Response:
        self.tokens_given += 1
        token = f"token{self.tokens_given}"
        response = reply({"csrfToken": token})
        response.headers = Headers(
            [("set-cookie", f"__Host-next-auth.csrf-token={token}%7Chash; Path=/; Secure")]
        )
        return response


async def list_jobs(site: Site, board: Board = BOARD) -> BoardListing:
    async with fake_site(site.answer) as http:
        return await dayforce.fetcher.list_jobs(board, http)


def page(numbers: range, total: int) -> dict:
    rows = [{"jobPostingId": number, "jobTitle": f"Job {number}"} for number in numbers]
    return {"jobPostings": rows, "maxCount": total, "count": len(rows)}
