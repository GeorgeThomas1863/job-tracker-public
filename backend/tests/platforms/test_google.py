import json
from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing
from app.scrapers.platforms import google

BOARD = Board(Platform.google, "google")


@pytest.fixture(autouse=True)
def no_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(google, "PAGE_DELAY", 0)


async def test_every_page_is_listed_up_to_the_total() -> None:
    listing = await list_jobs([[job("1"), job("2")], [job("3")]], total=3)
    assert [found.source_id for found in listing.jobs] == ["1", "2", "3"]
    assert listing.is_complete


async def test_a_job_reads_its_own_fields() -> None:
    first = (await list_jobs([[job("7")]], total=1)).jobs[0]
    assert first.url == "https://www.google.com/about/careers/applications/jobs/results/7"
    assert first.location == "Alphaton, TX, USA; Hilltown, Israel"
    assert first.country_codes == ["US", "IL"]
    assert first.salary == "$150,000-$200,000"
    assert first.posted_at == datetime(2026, 12, 1, tzinfo=UTC)
    assert first.description == (
        "Pay is $150,000-$200,000.\n\nResponsibilities\n\nLead.\n\nDegree.\n\nRemote too.\n\nApply."
    )


async def test_a_bad_row_is_skipped() -> None:
    listing = await list_jobs([[job("1"), ["2"]]], total=2)
    assert [found.source_id for found in listing.jobs] == ["1"]


async def test_pages_that_run_out_before_the_total_are_incomplete() -> None:
    listing = await list_jobs([[job("1")], None], total=5)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


@pytest.mark.parametrize(
    ("body", "status"),
    [("<html>consent</html>", 200), ("", 403), ("AF_initDataCallback({key: 'ds:1', data:x", 200)],
)
async def test_a_page_without_job_data_is_an_error(body: str, status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        with pytest.raises(BoardError):
            await google.fetcher.list_jobs(BOARD, http)


async def list_jobs(pages: list[list | None], total: int) -> BoardListing:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        rows = pages[int(url.rsplit("page=", 1)[1]) - 1]
        data = json.dumps([rows, None, total, 20])
        script = f"AF_initDataCallback({{key: 'ds:1', hash: '2', data:{data}, sideChannel: {{}}}});"
        return reply(f"<html><script>{script}</script></html>")

    async with fake_site(answer) as http:
        return await google.fetcher.list_jobs(BOARD, http)


def job(job_id: str) -> list:
    values: list = [None] * 19
    values[0], values[1] = job_id, "Engineer"
    values[3], values[4] = [None, "<p>Lead.</p>"], [None, "<p>Degree.</p>"]
    values[9] = [
        ["Alphaton, TX, USA", [], "Alphaton", None, "TX", "US"],
        ["Hilltown, Israel", [], "Hilltown", None, None, "IL"],
    ]
    values[10] = [None, "<p>Pay is $150,000-$200,000.</p>"]
    values[12] = [1796083200, 0]
    values[15], values[18] = [None, "Apply."], [None, "Remote too."]
    return values


async def test_a_row_with_a_short_place_does_not_fail_the_board() -> None:
    short = job("2")
    short[9] = [["Alphaton, TX, USA"]]
    listing = await list_jobs([[job("1"), short]], total=2)
    assert [found.source_id for found in listing.jobs] == ["1"]
