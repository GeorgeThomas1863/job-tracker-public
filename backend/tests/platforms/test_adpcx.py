from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing
from app.scrapers.platforms import adpcx

BOARD = Board(Platform.adpcx, "acme")


async def test_a_posting_is_read_from_the_listing() -> None:
    listing = await list_jobs(sample("adpcx_listing.json"))
    assert listing.is_complete
    job, abroad = listing.jobs
    assert job.url == "https://myjobs.adp.com/acme/cx/job-details?reqId=5001245113206"
    assert job.title == "Store Manager"
    assert job.description == "Run the store.\nPay $50,000 - $60,000\n\nTwo years."
    assert job.salary == "$50,000 - $60,000"
    assert job.location == "Cedar Rapids, IA, United States"
    assert job.country_codes == ["US"]
    assert job.posted_at == datetime(2026, 12, 24, 15, 32, 27, tzinfo=UTC)
    assert abroad.location == "Washington D.C., DC; Humphreys, Korea"
    assert abroad.country_codes == ["KR"]


async def test_every_page_is_asked_for_without_imitating_a_browser() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append((url, kwargs))
        if "career-site" in url:
            return reply({"myJobsToken": "secret"})
        start = 100 if "$skip=100" in url else 0
        return reply(page(range(start, min(start + 100, 130)), 130))

    async with fake_site(answer) as http:
        listing = await adpcx.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 130
    assert listing.is_complete
    assert [kwargs["impersonate"] for _, kwargs in requested] == [None, None, None]
    assert requested[1][1]["headers"]["myjobstoken"] == "secret"


async def test_an_empty_list_with_count_zero_is_an_error() -> None:
    with pytest.raises(BoardError, match="count 0"):
        await list_jobs({"count": 0, "jobRequisitions": []})


async def test_a_fake_empty_later_page_leaves_the_listing_incomplete() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if "career-site" in url:
            return reply({"myJobsToken": "secret"})
        if "$skip=0&" in url:
            return reply(page(range(100), 130))
        return reply({"count": 0, "jobRequisitions": []})

    async with fake_site(answer) as http:
        listing = await adpcx.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 100
    assert not listing.is_complete


async def test_a_row_without_an_id_leaves_the_rest_listed() -> None:
    body = page(range(2), 2)
    del body["jobRequisitions"][0]["reqId"]
    listing = await list_jobs(body)
    assert [job.source_id for job in listing.jobs] == ["1"]


@pytest.mark.parametrize(
    ("config", "status"), [({}, 200), ({"message": "Careersite not found"}, 400), ("", 403)]
)
async def test_a_site_without_a_token_is_an_error(config: str | dict, status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply(config, status)) as http:
        with pytest.raises(BoardError):
            await adpcx.fetcher.list_jobs(BOARD, http)


async def list_jobs(body: str | dict) -> BoardListing:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        return reply({"myJobsToken": "secret"} if "career-site" in url else body)

    async with fake_site(answer) as http:
        return await adpcx.fetcher.list_jobs(BOARD, http)


def page(numbers: range, total: int) -> dict:
    rows = [{"reqId": str(number), "jobTitle": f"Job {number}"} for number in numbers]
    return {"count": total, "jobRequisitions": rows}
