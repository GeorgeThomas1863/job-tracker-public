"""What every board that answers page by page must do, shown on two of them."""

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardListing
from app.scrapers.platforms import listings, smartrecruiters, workable

BOARD = Board(Platform.smartrecruiters, "acme")
GOOD = {"id": "1", "name": "Developer"}
LATER = {"id": "2", "name": "Tester"}
BAD = {"id": "bad"}


async def test_a_page_of_unusable_rows_does_not_hide_later_jobs() -> None:
    listing = await list_pages([[GOOD], [BAD], [LATER]], total=3)
    assert [job.source_id for job in listing.jobs] == ["1", "2"]
    assert listing.is_complete


async def test_a_repeated_page_is_never_counted_toward_the_total() -> None:
    listing = await list_pages([[GOOD, BAD], [GOOD, BAD]], total=3)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_a_site_that_never_ends_stops_at_the_page_limit(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(listings, "MAX_PAGES", 3)
    pages = [[{"id": str(number), "name": "Developer"}] for number in range(10)]
    listing = await list_pages(pages, total=None)
    assert len(listing.jobs) == 3
    assert not listing.is_complete
    assert "limit of 3 pages" in caplog.text


async def test_empty_pages_with_ever_new_tokens_end(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(workable, "REQUEST_DELAY", 0)
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        if len(requested) > 50:
            return reply("Blocked", 403)
        row = {"id": "1", "shortcode": "SC1", "title": "Developer"}
        rows = [row] if len(requested) == 1 else []
        return reply({"results": rows, "nextPage": f"token-{len(requested)}"})

    async with fake_site(answer) as http:
        listing = await workable.fetcher.list_jobs(Board(Platform.workable, "acme"), http)
    assert len(requested) == 3
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def list_pages(pages: list[list[dict]], total: int | None) -> BoardListing:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        number = int(url.split("offset=")[1]) // smartrecruiters.PAGE_SIZE
        rows = pages[number] if number < len(pages) else []
        return reply({"content": rows} | ({} if total is None else {"totalFound": total}))

    async with fake_site(answer) as http:
        return await smartrecruiters.fetcher.list_jobs(BOARD, http)
