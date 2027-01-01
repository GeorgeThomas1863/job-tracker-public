import json

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting
from app.scrapers.platforms import apple

BOARD = Board(Platform.apple, "apple")
JOB_URL = "https://jobs.apple.com/en-us/details/200-0836/engineer"


@pytest.fixture(autouse=True)
def no_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(apple, "PAGE_DELAY", 0)
    monkeypatch.setattr(apple, "EMPTY_PAGE_DELAY", 0)


async def test_every_page_is_listed_up_to_the_total() -> None:
    listing, _ = await list_jobs([[row("200-0836"), row("200-0157")], [row("PIPE-300")]], total=3)
    assert [job.source_id for job in listing.jobs] == ["200-0836", "200-0157", "PIPE-300"]
    assert listing.is_complete
    first, pipeline = listing.jobs[0], listing.jobs[2]
    assert first.url == JOB_URL
    assert pipeline.url == "https://jobs.apple.com/en-us/details/300/engineer"
    assert first.location == "Quebecton, California, United States"
    assert (first.country_codes, first.is_remote) == (["US"], True)


async def test_an_empty_answer_is_asked_again_before_it_is_believed() -> None:
    listing, requested = await list_jobs([[row("200-0836")]], total=1, empty_answers=2)
    assert listing.is_complete
    assert len(requested) == 3


async def test_a_search_that_stays_empty_is_an_error() -> None:
    with pytest.raises(BoardError):
        await list_jobs([[row("200-0836")]], total=1, empty_answers=99)


async def test_a_page_that_stays_empty_leaves_the_listing_incomplete() -> None:
    listing, _ = await list_jobs([[row("200-0836")], []], total=2)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_a_bad_row_is_skipped() -> None:
    bad = row("200-0157")
    del bad["postingTitle"]
    listing, _ = await list_jobs([[row("200-0836"), bad]], total=2)
    assert [job.source_id for job in listing.jobs] == ["200-0836"]


async def test_a_posting_joins_its_sections_and_reads_the_pay_footer() -> None:
    footer = "The base pay range for this role is between $184,700 and $277,600.<br>"
    posting = await fetch_posting(
        page(
            {
                "jobDetails": {
                    "jobsData": {
                        "jobSummary": "Summary.",
                        "minimumQualifications": "Seven years.",
                        "postingFooters": [{"localizations": {"en_US": [{"content": footer}]}}],
                    }
                }
            }
        )
    )
    assert posting.description == "Summary.\n\nMinimum Qualifications\n\nSeven years."
    assert posting.salary == "$184,700 - $277,600"


@pytest.mark.parametrize("status", [404, 410])
async def test_a_removed_posting_is_gone(status: int) -> None:
    with pytest.raises(JobGone):
        await fetch_posting("", status)


@pytest.mark.parametrize(("body", "status"), [("", 403), ("<html>Checking</html>", 200)])
async def test_a_block_is_not_mistaken_for_removal(body: str, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(body, status)
    assert not isinstance(error.value, JobGone)


async def fetch_posting(body: str, status: int = 200) -> JobPosting:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        return await apple.fetcher.fetch_posting(BOARD, JOB_URL, "200-0836", http)


async def list_jobs(
    pages: list[list[dict]], total: int, empty_answers: int = 0
) -> tuple[BoardListing, list[str]]:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        number = int(url.rsplit("page=", 1)[1]) - 1
        is_empty = len(requested) <= empty_answers or number >= len(pages) or not pages[number]
        search = {
            "searchResults": [] if is_empty else pages[number],
            "totalRecords": 0 if is_empty else total,
        }
        return reply(page({"search": search}))

    async with fake_site(answer) as http:
        return await apple.fetcher.list_jobs(BOARD, http), requested


def page(loader_data: dict) -> str:
    text = json.dumps(json.dumps({"loaderData": loader_data}))
    return f"<script>window.__staticRouterHydrationData = JSON.parse({text});</script>"


def row(row_id: str) -> dict:
    return {
        "id": row_id,
        "positionId": row_id.removeprefix("PIPE-").split("-")[0],
        "postingTitle": "Engineer",
        "transformedPostingTitle": "engineer",
        "homeOffice": True,
        "locations": [
            {
                "name": "Quebecton",
                "stateProvince": "California",
                "countryName": "United States",
                "countryID": "iso-country-USA",
            }
        ],
    }
