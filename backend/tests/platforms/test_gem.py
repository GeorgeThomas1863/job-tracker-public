from datetime import UTC, datetime

import pytest
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing
from app.scrapers.platforms import gem

BOARD = Board(Platform.gem, "acme")


async def test_every_job_in_every_country_is_listed() -> None:
    requested = []
    listing = await list_jobs(sample("gem_jobs.json"), requested=requested)
    assert requested == ["https://api.gem.com/job_board/v0/acme/job_posts/"]
    assert listing.is_complete
    first, second = listing.jobs
    assert (first.department, first.location, first.is_remote) == (
        "Security",
        "United States",
        True,
    )
    assert first.description == "Defend the network.\nPay: $150,000 - $180,000"
    assert first.salary == "$150,000 - $180,000"
    assert first.posted_at == datetime(2026, 12, 1, tzinfo=UTC)
    assert (second.department, second.location, second.is_remote) == (
        None,
        "Betaburg, Germany",
        False,
    )


async def test_a_bad_row_leaves_the_listing_incomplete() -> None:
    good = {"id": "1", "title": "Nurse", "absolute_url": "https://jobs.gem.com/acme/1"}
    listing = await list_jobs([good, {"id": "2"}])
    assert [job.source_id for job in listing.jobs] == ["1"]
    assert not listing.is_complete


@pytest.mark.parametrize(("body", "status"), [("<title>Application Error</title>", 503), ({}, 200)])
async def test_a_failing_site_is_an_error(
    body: str | dict, status: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.scrapers.http.RETRY_DELAYS", ())
    with pytest.raises(BoardError):
        await list_jobs(body, status)


async def test_a_board_id_that_is_not_one_path_part_is_refused() -> None:
    with pytest.raises(BoardError):
        await gem.fetcher.list_jobs(Board(Platform.gem, "../x"), None)


async def list_jobs(body: object, status: int = 200, requested: list | None = None) -> BoardListing:
    def answer(method: str, url: str, **kwargs: object):
        if requested is not None:
            requested.append(url)
        return reply(body, status)

    async with fake_site(answer) as http:
        return await gem.fetcher.list_jobs(BOARD, http)
