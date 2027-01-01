import json

import pytest
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone, JobPosting
from app.scrapers.platforms import breezy

BOARD = Board(Platform.breezy, "acme")
JOB_URL = "https://acme.breezy.hr/p/e8ac32de82d9-chief-of-staff"


async def test_every_position_is_listed_with_its_places() -> None:
    async with fake_site(lambda *args, **kwargs: reply(sample("breezy_positions.json"))) as http:
        listing = await breezy.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    first, second = listing.jobs
    assert (first.source_id, first.url) == ("e8ac32de82d9", JOB_URL)
    assert (first.location, first.country_codes) == ("Charlieton, IL; Limaton, GB", ["US", "GB"])
    assert (first.is_remote, first.salary) == (True, "$20.13 / hour")
    assert (second.location, second.is_remote, second.salary) == ("Portsample, ME", False, None)


async def test_a_position_without_a_link_leaves_the_listing_incomplete() -> None:
    rows = [{"id": "1", "name": "Nurse"}]
    async with fake_site(lambda *args, **kwargs: reply(json.dumps(rows))) as http:
        listing = await breezy.fetcher.list_jobs(BOARD, http)
    assert not listing.jobs
    assert not listing.is_complete


async def test_a_posting_keeps_its_nested_description() -> None:
    posting = await fetch_posting(sample("breezy_posting.html"))
    assert posting.description == "About the Job\nRun the team."


async def test_a_removed_posting_is_gone() -> None:
    with pytest.raises(JobGone):
        await fetch_posting("", 404)


@pytest.mark.parametrize(("body", "status"), [("", 403), ("<title>Just a moment</title>", 200)])
async def test_a_block_is_not_mistaken_for_removal(body: str, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(body, status)
    assert not isinstance(error.value, JobGone)


async def fetch_posting(body: str, status: int = 200) -> JobPosting:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        return await breezy.fetcher.fetch_posting(BOARD, JOB_URL, "1", http)
