import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fake_site import serving_json

from app.enums import Platform
from app.scrapers.base import Board, BoardError, ListedJob
from app.scrapers.platforms.lever import fetcher

SAMPLE = Path(__file__).parent / "samples" / "lever.json"
BOARD = Board(Platform.lever, "testco")


async def test_lever_job_is_listed_with_its_full_text_and_details() -> None:
    listing = await fetcher.list_jobs(BOARD, serving_json(read_sample()))

    assert listing.is_complete
    assert listing.jobs == [
        ListedJob(
            source_id="job-1",
            url="https://jobs.lever.co/testco/job-1",
            title="Security Engineer",
            department="Security",
            location="Singapore",
            country_codes=["SG"],
            is_remote=False,
            salary="$120,000 - $150,000 USD (per-year-salary)",
            posted_at=datetime(2023, 11, 14, 22, 13, 20, tzinfo=UTC),
            description=(
                "We defend the network.\n\nRequirements\n\nFive years\n\nEqual opportunity employer."
            ),
        )
    ]


@pytest.mark.parametrize(
    "broken", [{"text": ""}, {"id": None}, {"hostedUrl": "javascript:alert(1)"}]
)
async def test_a_bad_job_is_skipped_by_name_and_the_listing_is_incomplete(
    broken: dict, caplog: pytest.LogCaptureFixture
) -> None:
    good = read_sample()[0]
    bad = {**good, "id": "job-2", "text": "Broken Role", **broken}

    listing = await fetcher.list_jobs(BOARD, serving_json([good, bad]))

    assert [job.source_id for job in listing.jobs] == ["job-1"]
    assert not listing.is_complete
    assert "Skipped lever testco job" in caplog.text


async def test_an_empty_board_is_not_a_complete_listing() -> None:
    listing = await fetcher.list_jobs(BOARD, serving_json([]))

    assert not listing.jobs
    assert not listing.is_complete


async def test_a_response_that_is_not_a_job_list_fails_the_board() -> None:
    with pytest.raises(BoardError, match="testco"):
        await fetcher.list_jobs(BOARD, serving_json({"ok": False}))


def read_sample() -> list:
    return json.loads(SAMPLE.read_text(encoding="utf-8"))
