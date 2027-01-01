from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply, sample

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone, JobPosting
from app.scrapers.platforms import oracle

BOARD = Board(Platform.oracle, "CX", "acme.fa.us2.oraclecloud.com")
JOB_URL = "https://acme.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX/job/1"


async def test_every_page_of_requisitions_is_listed() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        start = 26 if "offset=25" in url else 1
        rows = requisitions(start, min(start + 24, 30))
        return reply({"items": [{"TotalJobsCount": 30, "requisitionList": rows}]})

    async with fake_site(answer) as http:
        listing = await oracle.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 30
    assert listing.is_complete
    assert len(requested) == 2
    assert "expand=requisitionList.secondaryLocations" in requested[0]
    assert "siteNumber=CX," in requested[0]
    first = listing.jobs[0]
    assert (first.source_id, first.url, first.country_codes) == ("1", JOB_URL, ["US"])
    assert first.is_remote
    assert first.posted_at == datetime(2026, 12, 20, tzinfo=UTC)


async def test_a_us_second_location_counts_as_a_country_of_the_job() -> None:
    rows = requisitions(1, 1)
    rows[0] |= {
        "PrimaryLocation": "LIMATON, United Kingdom",
        "PrimaryLocationCountry": "GB",
        "secondaryLocations": [
            {"Name": "Alphaton, TX, United States", "CountryCode": "US"},
            {"Name": "JULIETTOV, Czech Republic", "CountryCode": "CZ"},
        ],
    }
    answer = reply({"items": [{"TotalJobsCount": 1, "requisitionList": rows}]})
    async with fake_site(lambda *args, **kwargs: answer) as http:
        listing = await oracle.fetcher.list_jobs(BOARD, http)
    job = listing.jobs[0]
    assert job.country_codes == ["GB", "US", "CZ"]
    assert (
        job.location
        == "LIMATON, United Kingdom; Alphaton, TX, United States; JULIETTOV, Czech Republic"
    )


async def test_a_row_without_a_title_is_skipped_and_the_rest_are_listed() -> None:
    rows = requisitions(1, 2)
    del rows[0]["Title"]
    answer = reply({"items": [{"TotalJobsCount": 2, "requisitionList": rows}]})
    async with fake_site(lambda *args, **kwargs: answer) as http:
        listing = await oracle.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["2"]
    assert listing.is_complete


async def test_an_answer_without_requisitions_is_an_error() -> None:
    async with fake_site(lambda *args, **kwargs: reply({"items": []})) as http:
        with pytest.raises(BoardError):
            await oracle.fetcher.list_jobs(BOARD, http)


async def test_a_posting_joins_its_description_sections() -> None:
    posting = await fetch_posting(sample("oracle_posting.json"))
    assert posting.description == "Lead the network build.\nTen years & more."
    assert posting.location == "Novaton, TN, United States"


@pytest.mark.parametrize(("body", "status"), [({"items": []}, 200), ("", 404), ("", 410)])
async def test_a_removed_posting_is_gone(body: str | dict, status: int) -> None:
    with pytest.raises(JobGone):
        await fetch_posting(body, status)


@pytest.mark.parametrize(("body", "status"), [("", 403), ("<html>Checking</html>", 200)])
async def test_a_block_is_not_mistaken_for_removal(body: str, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(body, status)
    assert not isinstance(error.value, JobGone)


async def fetch_posting(body: str | dict, status: int = 200) -> JobPosting:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        return await oracle.fetcher.fetch_posting(BOARD, JOB_URL, "1", http)


def requisitions(first: int, last: int) -> list[dict]:
    result = []
    for number in range(first, last + 1):
        result.append(
            {
                "Id": str(number),
                "Title": f"Developer {number}",
                "PostedDate": "2026-12-20",
                "PrimaryLocation": "United States",
                "PrimaryLocationCountry": "US",
                "WorkplaceType": "Remote",
            }
        )
    return result
