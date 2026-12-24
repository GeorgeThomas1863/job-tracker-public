import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from curl_cffi.requests.exceptions import HTTPError, Timeout

from app.enums import Platform
from app.scrapers.base import Board, BoardError
from app.scrapers.http import HttpClient
from app.scrapers.platforms.ashby import fetcher

SAMPLE = json.loads((Path(__file__).parent / "samples" / "ashby.json").read_text(encoding="utf-8"))
BOARD = Board(Platform.ashby, "testco")


async def test_ashby_job_keeps_pay_and_a_hybrid_job_is_not_remote() -> None:
    http = AsyncMock(spec=HttpClient)
    http.get_json.return_value = SAMPLE

    listing = await fetcher.list_jobs(BOARD, http)

    job = listing.jobs[0]
    assert listing.is_complete
    assert (job.source_id, job.salary, job.country_codes) == ("job-1", "$120K - $150K", ["US"])
    assert job.is_remote is False
    assert job.description == "We defend the network."
    assert "includeCompensation=true" in http.get_json.await_args.args[0]


async def test_a_timeout_is_retried_without_pay() -> None:
    http = AsyncMock(spec=HttpClient)
    http.get_json.side_effect = [Timeout("too slow"), SAMPLE]

    listing = await fetcher.list_jobs(BOARD, http)

    assert len(listing.jobs) == 1
    assert "includeCompensation" not in http.get_json.await_args.args[0]


async def test_other_failures_are_not_retried() -> None:
    http = AsyncMock(spec=HttpClient)
    http.get_json.side_effect = HTTPError("HTTP 404")

    with pytest.raises(BoardError, match="testco"):
        await fetcher.list_jobs(BOARD, http)

    assert http.get_json.await_count == 1
