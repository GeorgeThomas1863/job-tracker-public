from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone, JobPosting
from app.scrapers.platforms import adp

BOARD = Board(Platform.adp, "763ab4b5-fa9c-4fbd-a3df-9e642ec1d02f")
SHELL = {"postingInstructions": [], "links": [], "requisitionLocations": []}


async def test_a_listed_job_is_read() -> None:
    async with fake_site(lambda *args, **kwargs: reply(sample("adp_listing.json"))) as http:
        listing = await adp.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    office, remote = listing.jobs
    assert office.source_id == "9201819960179_233"
    assert office.url == (
        "https://workforcenow.adp.com/mascsr/default/mdf/recruitment/recruitment.html"
        f"?cid={BOARD.board_id}&selectedMenuKey=CareerCenter&jobId=9201819960179_233"
    )
    assert office.location == "Testville, TX"
    assert office.salary == "$60,000 - $65,000 USD (Annually)"
    assert office.posted_at == datetime(2026, 11, 19, 2, 56, tzinfo=UTC)
    assert remote.location == "Remote - DC Area, US"
    assert remote.salary is None


async def test_pages_start_at_one_and_reach_the_total() -> None:
    skips = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        skip = int(url.rsplit("=", 1)[1])
        skips.append(skip)
        return reply(page(range(skip, min(skip + 20, 31)), 30))

    async with fake_site(answer) as http:
        listing = await adp.fetcher.list_jobs(BOARD, http)
    assert skips == [1, 21]
    assert len(listing.jobs) == 30
    assert listing.is_complete


async def test_a_row_without_a_title_leaves_the_rest_listed() -> None:
    body = page(range(2), 2)
    del body["jobRequisitions"][0]["requisitionTitle"]
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        listing = await adp.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["1"]


@pytest.mark.parametrize(("body", "status"), [("<html>Not Found</html>", 404), ("", 403)])
async def test_a_refused_listing_is_an_error(body: str, status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        with pytest.raises(BoardError):
            await adp.fetcher.list_jobs(BOARD, http)


async def test_a_posting_has_its_description() -> None:
    posting = await fetch_posting(sample("adp_posting.json"))
    assert posting.description == "NERC’s mission.\nPay is listed."
    assert posting.location == "Testville, TX"


@pytest.mark.parametrize(("body", "status"), [(SHELL, 200), ("", 404), ("", 410)])
async def test_a_removed_posting_is_gone(body: str | dict, status: int) -> None:
    with pytest.raises(JobGone):
        await fetch_posting(body, status)


@pytest.mark.parametrize(("body", "status"), [("", 403), ("<html>Checking</html>", 200), ({}, 200)])
async def test_a_block_is_not_mistaken_for_removal(body: str | dict, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(body, status)
    assert not isinstance(error.value, JobGone)


async def fetch_posting(body: str | dict, status: int = 200) -> JobPosting:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        return await adp.fetcher.fetch_posting(BOARD, "unused", "9201819960179_233", http)


def page(numbers: range, total: int) -> dict:
    rows = [{"itemID": str(number), "requisitionTitle": f"Job {number}"} for number in numbers]
    return {"jobRequisitions": rows, "meta": {"totalNumber": total}}
