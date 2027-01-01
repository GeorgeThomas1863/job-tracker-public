import pytest
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing
from app.scrapers.platforms import jibe

BOARD = Board(Platform.jibe, "acme", "acme.jibeapply.com")


async def test_a_job_is_read_from_the_sites_own_fields() -> None:
    job = {
        "slug": "77",
        "title": "Analyst",
        "language": "en-us",
        "categories": [{"name": "Finance"}],
        "city": "Alphaton",
        "state": "Texas",
        "country": "United States",
        "tags2": ["Full Time", "Remote"],
        "description": "<p>Count things.</p>",
    }

    listed = (await list_jobs({"jobs": [{"data": job}], "totalCount": 1})).jobs[0]

    assert listed.source_id == "77"
    assert listed.url == "https://acme.jibeapply.com/jobs/77?lang=en-us"
    assert listed.department == "Finance"
    assert listed.location == "Alphaton, Texas, United States"
    assert listed.country_codes == ["US"]
    assert listed.is_remote


async def test_a_bad_row_leaves_the_listing_incomplete() -> None:
    rows = [{"data": {"slug": "1", "title": "Analyst"}}, {"data": {"slug": "2"}}]

    listing = await list_jobs({"jobs": rows, "totalCount": 2})

    assert [job.source_id for job in listing.jobs] == ["1"]
    assert not listing.is_complete


async def test_an_empty_board_is_not_reported_as_complete() -> None:
    listing = await list_jobs({"jobs": [], "totalCount": 0})

    assert not listing.jobs
    assert not listing.is_complete


@pytest.mark.parametrize(
    ("body", "status"), [("<title>Temporarily Unavailable</title>", 200), ("", 403)]
)
async def test_a_site_that_is_down_or_blocks_fails_the_board(body: str, status: int) -> None:
    with pytest.raises(BoardError):
        await list_jobs(body, status)


async def list_jobs(body: str | dict, status: int = 200) -> BoardListing:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        return await jibe.fetcher.list_jobs(BOARD, http)
