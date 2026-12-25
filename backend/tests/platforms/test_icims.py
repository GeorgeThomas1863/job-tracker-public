import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from curl_cffi.requests.exceptions import HTTPError

from app.enums import Platform
from app.scrapers.base import Board, BoardError
from app.scrapers.http import HttpClient
from app.scrapers.locations import infer_location
from app.scrapers.platforms.icims import fetcher

SAMPLE = Path(__file__).parent / "samples" / "icims.json"
BOARD = Board(Platform.icims, "testco", "careers.testco.com")


async def test_icims_job_is_listed_with_its_link_text_and_pay() -> None:
    listing = await fetcher.list_jobs(BOARD, serving(make_page(["4852"], total=1)))

    job = listing.jobs[0]
    assert listing.is_complete
    assert job.source_id == "R-4852"
    assert job.url == "https://careers.testco.com/jobs/4852"
    assert job.description == "About\nDefend the platform.\n\nFive years of experience."
    assert job.salary == "$120,000 - $180,000"
    assert job.is_remote is None
    assert (job.country_codes, infer_location(job.location)[1]) == (["US"], True)


async def test_pages_start_at_one_and_stop_at_the_total() -> None:
    http = serving(make_page(["1", "2"], total=3), make_page(["3"], total=3))

    listing = await fetcher.list_jobs(BOARD, http)

    assert [job.source_id for job in listing.jobs] == ["R-1", "R-2", "R-3"]
    assert listing.is_complete
    assert [call.kwargs["params"]["page"] for call in http.get_json.await_args_list] == [1, 2]


async def test_an_empty_page_before_the_total_leaves_the_listing_incomplete() -> None:
    http = serving(make_page(["1"], total=3), make_page([], total=3))

    listing = await fetcher.list_jobs(BOARD, http)

    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_a_site_that_repeats_its_last_page_without_a_total_stops() -> None:
    page = make_page(["1"], total=None)
    http = serving(page, page)

    listing = await fetcher.list_jobs(BOARD, http)

    assert [job.source_id for job in listing.jobs] == ["R-1"]
    assert not listing.is_complete


async def test_a_failed_later_page_keeps_the_jobs_but_is_incomplete() -> None:
    http = serving(make_page(["1"], total=2), HTTPError("HTTP 503"))

    listing = await fetcher.list_jobs(BOARD, http)

    assert len(listing.jobs) == 1
    assert not listing.is_complete


@pytest.mark.parametrize("board", [BOARD, Board(Platform.icims, "testco")])
async def test_a_failed_first_page_or_a_missing_host_fails_the_board(board: Board) -> None:
    with pytest.raises(BoardError, match="testco"):
        await fetcher.list_jobs(board, serving(HTTPError("HTTP 503")))


def make_page(slugs: list[str], total: int | None) -> dict:
    row = json.loads(SAMPLE.read_text(encoding="utf-8"))["jobs"][0]
    rows = []
    for slug in slugs:
        rows.append({"data": {**row["data"], "slug": slug, "req_id": f"R-{slug}"}})
    return {"jobs": rows, "totalCount": total}


def serving(*responses: object) -> AsyncMock:
    http = AsyncMock(spec=HttpClient)
    http.get_json.side_effect = responses
    return http


async def test_an_unusable_row_leaves_the_listing_incomplete() -> None:
    page = make_page(["1", "2"], total=2)
    del page["jobs"][0]["data"]["title"]

    listing = await fetcher.list_jobs(BOARD, serving(page))

    assert [job.source_id for job in listing.jobs] == ["R-2"]
    assert not listing.is_complete
