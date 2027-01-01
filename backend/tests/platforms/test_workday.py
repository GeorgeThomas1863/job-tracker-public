from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from curl_cffi.requests.exceptions import Timeout
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting
from app.scrapers.locations import infer_location
from app.scrapers.platforms import workday

BOARD = Board(Platform.workday, "acme/careers", "acme.wd5.myworkdayjobs.com")
SITE = "https://acme.wd5.myworkdayjobs.com/careers"
JOB_URL = f"{SITE}/job/Alphaton/Engineer_R1"


@pytest.fixture(autouse=True)
def no_page_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(workday, "PAGE_DELAY", 0)


async def test_every_page_is_listed_using_the_first_total() -> None:
    listing = await list_pages(45, [rows(1, 20), rows(21, 40), rows(41, 45)])
    assert len(listing.jobs) == 45
    assert listing.is_complete
    first = listing.jobs[0]
    assert (first.source_id, first.url) == ("R1", f"{SITE}/job/Remote/Engineer_R1")
    assert infer_location(first.location)[1]


async def test_rows_that_stop_before_the_total_leave_the_listing_incomplete() -> None:
    listing = await list_pages(60, [rows(1, 20), []])
    assert len(listing.jobs) == 20
    assert not listing.is_complete


async def test_a_repeated_page_ends_the_listing() -> None:
    listing = await list_pages(60, [rows(1, 20), rows(1, 20)])
    assert len(listing.jobs) == 20
    assert not listing.is_complete


async def test_a_row_without_a_link_is_skipped_and_the_listing_stays_complete() -> None:
    listing = await list_pages(2, [[{"title": "No link"}, *rows(1, 1)], []])
    assert [job.source_id for job in listing.jobs] == ["R1"]
    assert listing.is_complete


async def test_a_board_cut_off_at_the_site_limit_is_not_complete(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(workday, "LISTING_CAP", 20)
    listing = await list_pages(20, [rows(1, 20)])
    assert not listing.is_complete


async def test_a_failed_later_page_keeps_the_jobs_already_found() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if kwargs["json"]["offset"]:
            return reply("blocked", 403)
        return reply({"total": 40, "jobPostings": rows(1, 20)})

    async with fake_site(answer) as http:
        listing = await workday.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 20
    assert not listing.is_complete


async def test_a_posting_is_read_as_plain_text() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        return reply(sample("workday_posting.json"))

    posting = await fetch_posting(answer)
    assert requested == [
        "https://acme.wd5.myworkdayjobs.com/wday/cxs/acme/careers/job/Alphaton/Engineer_R1"
    ]
    assert posting.description == "Build the sensor.\nWrite C & C++"
    assert posting.posted_at == datetime(2026, 12, 20, tzinfo=UTC)
    assert posting.location == (
        "NC-TEST-TOWN, 1000 SAMPLE PKWY; "
        "NC-FOXTON, 1000 SAMPLE CREEK BLVD, 2ND FL; North Carolina - Sample Point"
    )


@pytest.mark.parametrize("additional", [{}, {"additionalLocations": []}])
async def test_a_posting_without_additional_places_keeps_its_location(
    additional: dict,
) -> None:
    body = {
        "jobPostingInfo": {
            "jobDescription": "Care for patients.",
            "location": "Alphaton, TX",
            **additional,
        }
    }
    posting = await fetch_posting(lambda *args, **kwargs: reply(body))
    assert posting.location == "Alphaton, TX"


@pytest.mark.parametrize(("body", "status"), [("", 404), ("", 410), ({}, 200)])
async def test_a_removed_posting_is_gone(body: str | dict, status: int) -> None:
    with pytest.raises(JobGone):
        await fetch_posting(lambda *args, **kwargs: reply(body, status))


@pytest.mark.parametrize(("body", "status"), [("", 403), ("<html>Checking</html>", 200)])
async def test_a_block_is_not_mistaken_for_removal(body: str, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(lambda *args, **kwargs: reply(body, status))
    assert not isinstance(error.value, JobGone)


async def test_a_timeout_is_not_mistaken_for_removal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.scrapers.http.RETRY_DELAYS", ())

    def answer(*args: object, **kwargs: object) -> Response:
        raise Timeout("too slow")

    with pytest.raises(BoardError) as error:
        await fetch_posting(answer)
    assert not isinstance(error.value, JobGone)


async def list_pages(total: int, pages: list[list[dict]]) -> BoardListing:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        page = kwargs["json"]["offset"] // 20
        # Workday reports the total on the first page only.
        return reply({"total": 0 if page else total, "jobPostings": pages[page]})

    async with fake_site(answer) as http:
        return await workday.fetcher.list_jobs(BOARD, http)


async def fetch_posting(answer) -> JobPosting:
    async with fake_site(answer) as http:
        return await workday.fetcher.fetch_posting(BOARD, JOB_URL, "R1", http)


def rows(first: int, last: int) -> list[dict]:
    result = []
    for number in range(first, last + 1):
        result.append(
            {
                "title": f"Engineer {number}",
                "externalPath": f"/job/Remote/Engineer_R{number}",
                "locationsText": "Remote, USA",
                "postedOn": "Posted Today",
            }
        )
    return result
