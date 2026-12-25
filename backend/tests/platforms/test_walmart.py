import json

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone, JobPosting
from app.scrapers.platforms.walmart import fetcher

BOARD = Board(Platform.walmart, "walmart")
URL = "https://careers.walmart.com/us/en/jobs/R-12"
JOB = {
    "jobPostingTitle": "Baker &amp; Packer",
    "jobPostingDescription": "<p>Bake</p>",
    "jobPostingStartDate": "2026-04-14T00:00:00.000+00:00",
    "primaryLocation": {"city": "BENTONVILLE", "stateCode": "AR", "countryCode": "US"},
    "payRange": [{"min": "17.00", "max": "25.00"}],
    "payFrequency": "Hourly",
    "requisitionStatus": {"id": "OPEN"},
}


def page(job: dict | None) -> str:
    state = json.dumps({"props": {"pageProps": {"jobDetails": job}}})
    return f"<script id=__NEXT_DATA__ type=application/json>{state}</script>"


async def read(body: str) -> JobPosting:
    http = fake_site(lambda method, url, **kwargs: reply(body, url=url))
    return await fetcher.fetch_posting(BOARD, URL, "R-12", http)


async def test_the_listing_holds_untitled_jobs_newest_first() -> None:
    links = [URL.replace("R-12", "R-9"), URL, URL, "https://careers.walmart.com/us/en/about"]
    xml = f"<urlset>{''.join(f'<url><loc>{link}</loc></url>' for link in links)}</urlset>"
    http = fake_site(lambda method, url, **kwargs: reply(xml, url=url))
    listing = await fetcher.list_jobs(BOARD, http)
    assert [(job.source_id, job.title) for job in listing.jobs] == [("R-12", ""), ("R-9", "")]
    assert listing.is_complete


async def test_a_cut_off_sitemap_fails() -> None:
    http = fake_site(lambda method, url, **kwargs: reply(f"<urlset><loc>{URL}</loc>", url=url))
    with pytest.raises(BoardError):
        await fetcher.list_jobs(BOARD, http)


async def test_a_posting_gives_title_place_and_pay() -> None:
    posting = await read(page(JOB))
    assert (posting.title, posting.description) == ("Baker & Packer", "Bake")
    assert posting.location == "Bentonville, AR, US"
    assert posting.salary == "$17 - $25 (Hourly)"
    assert posting.posted_at.year == 2026


async def test_a_closed_job_is_gone() -> None:
    with pytest.raises(JobGone):
        await read(page(JOB | {"requisitionStatus": {"id": "CLOSED"}}))


async def test_a_redirect_to_job_not_found_is_gone() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        response = reply("", 307, url)
        response.headers["Location"] = "/us/en/job-not-found"
        return response

    with pytest.raises(JobGone):
        await fetcher.fetch_posting(BOARD, URL, "R-12", fake_site(answer))


async def test_a_page_without_job_details_is_a_failure_not_a_removal() -> None:
    with pytest.raises(BoardError) as raised:
        await read(page(None))
    assert not isinstance(raised.value, JobGone)


async def test_a_job_without_a_description_is_a_failed_read() -> None:
    with pytest.raises(BoardError):
        await read(page(JOB | {"jobPostingDescription": ""}))
