import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing
from app.scrapers.platforms import hrmdirect

BOARD = Board(Platform.hrmdirect, "acme")
SITE_ID = "6a64e868-c7c1-4485-2767-737b31b946e9"
CAREERS_PAGE = f'<script src="career-site.js" data-site-id="{SITE_ID}"></script>'


async def test_every_page_of_the_clearcompany_board_is_listed() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        if url == "https://apply.clearcompany.com/acme":
            return reply(CAREERS_PAGE)
        first = 101 if "pageIndex=1&" in url else 1
        return reply({"results": rows(first, min(first + 99, 130)), "totalCount": 130})

    listing = await list_jobs(answer)
    assert len(listing.jobs) == 130
    assert listing.is_complete
    assert requested[1] == (
        f"https://careers-api.clearcompany.com/v1/{SITE_ID}?pageIndex=0&pageSize=100"
    )
    first = listing.jobs[0]
    assert (first.source_id, first.url) == ("1", "https://apply.clearcompany.com/acme?jobId=1")
    assert (first.title, first.department) == ("Engineer 1", "Plant")
    assert (first.location, first.country_codes) == ("Zuluton DE", ["US"])
    assert first.description == "Run the plant."


async def test_a_row_without_a_title_is_skipped_and_the_rest_are_listed() -> None:
    jobs = rows(1, 2)
    del jobs[0]["positionTitle"]
    listing = await list_jobs(serving({"results": jobs, "totalCount": 2}))
    assert [job.source_id for job in listing.jobs] == ["2"]


async def test_an_empty_board_is_not_called_complete() -> None:
    listing = await list_jobs(serving({"results": [], "totalCount": 0}))
    assert listing.jobs == []
    assert not listing.is_complete


@pytest.mark.parametrize(("body", "status"), [("", 404), ("", 403), ("<html>Checking</html>", 200)])
async def test_a_missing_or_blocked_careers_page_is_an_error(body: str, status: int) -> None:
    with pytest.raises(BoardError):
        await list_jobs(lambda *args, **kwargs: reply(body, status))


async def test_a_board_id_that_would_change_the_address_is_refused() -> None:
    async with fake_site(serving({})) as http:
        with pytest.raises(BoardError):
            await hrmdirect.fetcher.list_jobs(Board(Platform.hrmdirect, "a/b"), http)


def serving(listing: dict):
    def answer(method: str, url: str, **kwargs: object) -> Response:
        return reply(listing if "careers-api" in url else CAREERS_PAGE)

    return answer


async def list_jobs(answer) -> BoardListing:
    async with fake_site(answer) as http:
        return await hrmdirect.fetcher.list_jobs(BOARD, http)


def rows(first: int, last: int) -> list[dict]:
    result = []
    for number in range(first, last + 1):
        result.append(
            {
                "id": str(number),
                "positionTitle": f"Engineer {number}",
                "departmentName": "Plant",
                "location": "Zuluton DE",
                "locations": [{"city": "Zuluton", "subdivision": "DE", "country": "US"}],
                "description": "<p>Run the plant.</p>",
            }
        )
    return result
