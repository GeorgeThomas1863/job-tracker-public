import json
from datetime import UTC, datetime

import pytest
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing
from app.scrapers.platforms import recruitee

BOARD = Board(Platform.recruitee, "acme")


async def test_an_offer_is_listed_with_its_text_places_and_pay() -> None:
    listing = await list_jobs(sample("recruitee_offers.json"))
    assert listing.is_complete
    job = listing.jobs[0]
    assert (job.source_id, job.url) == ("101", "https://careers.acme.com/o/account-executive")
    assert job.description == "Sell things.\n\nFive years."
    assert (
        job.location == "Alphaton, Texas, United States; Limaton, Greater Limaton, United Kingdom"
    )
    assert job.country_codes == ["US", "GB"]
    assert job.is_remote is False
    assert job.salary == "$90,000 - $110,000 USD (year)"
    assert job.posted_at == datetime(2026, 12, 21, 14, 58, 4, tzinfo=UTC)


async def test_a_bad_offer_leaves_the_listing_incomplete() -> None:
    offers = json.loads(sample("recruitee_offers.json"))["offers"]
    listing = await list_jobs({"offers": [*offers, {"id": 102}]})
    assert [job.source_id for job in listing.jobs] == ["101"]
    assert not listing.is_complete


@pytest.mark.parametrize(
    ("body", "status"),
    [({"error": "Not Found"}, 404), ("<title>Just a moment</title>", 200), ({}, 200)],
)
async def test_a_block_or_unknown_board_is_an_error(body: str | dict, status: int) -> None:
    with pytest.raises(BoardError):
        await list_jobs(body, status)


async def list_jobs(body: str | dict, status: int = 200) -> BoardListing:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        return await recruitee.fetcher.list_jobs(BOARD, http)
