import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from curl_cffi.requests import Response
from curl_cffi.requests.exceptions import HTTPError
from fake_site import serving_json

from app.enums import Platform
from app.scrapers.base import Board, BoardError
from app.scrapers.http import HttpClient
from app.scrapers.platforms.greenhouse import fetcher

SAMPLE = Path(__file__).parent / "samples" / "greenhouse.json"
BOARD = Board(Platform.greenhouse, "testco")


async def test_greenhouse_escaped_html_becomes_plain_text_with_pay() -> None:
    http = serving_json(read_sample())

    listing = await fetcher.list_jobs(BOARD, http)

    job = listing.jobs[0]
    assert listing.is_complete
    assert job.source_id == "123456"
    assert job.description == "Job description & duties."
    assert job.salary == "Base Salary: $120,000 - $150,000 USD"
    assert job.is_remote is True
    assert http.get_json.await_count == 1


@pytest.mark.parametrize(
    ("changes", "salary"),
    [
        (
            {"metadata": [{"name": "Salary Range", "value": "$80,000 - $95,000"}]},
            "$80,000 - $95,000",
        ),
        ({"content": "&lt;p&gt;Pay is $70,000 - $85,000.&lt;/p&gt;"}, "$70,000 - $85,000"),
    ],
)
async def test_salary_falls_back_to_other_places_when_there_is_no_pay_range(
    changes: dict, salary: str
) -> None:
    data = read_sample()
    data["jobs"][0].update({"pay_input_ranges": [], **changes})

    listing = await fetcher.list_jobs(BOARD, serving_json(data))

    assert listing.jobs[0].salary == salary


async def test_fewer_jobs_than_the_reported_total_is_incomplete() -> None:
    data = read_sample()
    data["meta"]["total"] = 2

    listing = await fetcher.list_jobs(BOARD, serving_json(data))

    assert not listing.is_complete


async def test_the_next_host_is_tried_when_one_fails() -> None:
    http = AsyncMock(spec=HttpClient)
    http.get_json.side_effect = [http_error(404), read_sample()]

    listing = await fetcher.list_jobs(BOARD, http)

    assert len(listing.jobs) == 1
    assert "boards-api.greenhouse.io" in http.get_json.await_args.args[0]


async def test_a_final_404_does_not_hide_an_earlier_block() -> None:
    http = AsyncMock(spec=HttpClient)
    http.get_json.side_effect = [http_error(429), http_error(404), http_error(404)]

    with pytest.raises(BoardError, match="429"):
        await fetcher.list_jobs(BOARD, http)


def read_sample() -> dict:
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def http_error(status: int) -> HTTPError:
    response = Response()
    response.status_code = status
    return HTTPError(f"HTTP {status}", 0, response)
