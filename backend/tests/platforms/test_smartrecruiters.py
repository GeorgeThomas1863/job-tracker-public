import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone
from app.scrapers.platforms import smartrecruiters

BOARD = Board(Platform.smartrecruiters, "acme")
URL = "https://jobs.smartrecruiters.com/acme/1"


async def test_all_pages_and_countries_are_listed() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        number = "2" if "offset=100" in url else "1"
        return reply({"content": [job(number)], "totalFound": 2})

    async with fake_site(answer) as http:
        listing = await smartrecruiters.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert len(requested) == 2
    assert [row.source_id for row in listing.jobs] == ["1", "2"]
    first = listing.jobs[0]
    assert first.url == URL
    assert first.country_codes == ["FR"]
    assert first.location == "Papaville, France"
    assert first.is_remote is True
    assert first.posted_at.isoformat() == "2026-12-20T00:00:00+00:00"


async def test_bad_rows_are_logged_and_counted(caplog: pytest.LogCaptureFixture) -> None:
    bad = job("2")
    del bad["name"]
    async with fake_site(
        lambda *args, **kwargs: reply({"content": [job("1"), bad], "totalFound": 2})
    ) as http:
        listing = await smartrecruiters.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert len(listing.jobs) == 1
    assert "missing title" in caplog.text


@pytest.mark.parametrize("total", [0, 4])
async def test_empty_or_repeated_pages_do_not_claim_completeness(total: int) -> None:
    rows = [job("1")] if total else []
    async with fake_site(
        lambda *args, **kwargs: reply({"content": rows, "totalFound": total})
    ) as http:
        listing = await smartrecruiters.fetcher.list_jobs(BOARD, http)
    assert not listing.is_complete


async def test_posting_includes_every_description_section() -> None:
    data = {
        "jobAd": {
            "sections": {
                "jobDescription": {"text": "<p>Build systems.</p>"},
                "qualifications": {"text": "Know Python."},
                "additionalInformation": {"text": "All countries welcome."},
            }
        }
    }
    async with fake_site(lambda *args, **kwargs: reply(data)) as http:
        posting = await smartrecruiters.fetcher.fetch_posting(BOARD, URL, "1", http)
    assert posting.description == "Build systems.\n\nKnow Python.\n\nAll countries welcome."


@pytest.mark.parametrize("status", [404, 410])
async def test_removed_posting_is_gone(status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply("", status)) as http:
        with pytest.raises(JobGone):
            await smartrecruiters.fetcher.fetch_posting(BOARD, URL, "1", http)


@pytest.mark.parametrize(
    ("body", "status"), [("", 403), ("<html>Challenge</html>", 200), ({}, 200)]
)
async def test_blocks_are_errors_not_removals(body: str | dict, status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        with pytest.raises(BoardError) as error:
            await smartrecruiters.fetcher.fetch_posting(BOARD, URL, "1", http)
    assert not isinstance(error.value, JobGone)


async def test_invalid_company_is_rejected_before_request() -> None:
    async with fake_site(lambda *args, **kwargs: pytest.fail("unexpected request")) as http:
        with pytest.raises(BoardError):
            await smartrecruiters.fetcher.list_jobs(
                Board(Platform.smartrecruiters, "../other"), http
            )


async def test_a_failed_later_page_preserves_jobs_without_closing_missing_jobs() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if "offset=100" in url:
            return reply("Blocked", 403)
        return reply({"content": [job("1")], "totalFound": 2})

    async with fake_site(answer) as http:
        listing = await smartrecruiters.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_only_the_boards_own_fields_supply_salary_and_remote() -> None:
    row = job("1")
    row["compensation"] = {"min": 100000, "max": 120000, "currency": "EUR"}
    row["location"] = {"fullLocation": "Remote"}
    async with fake_site(
        lambda *args, **kwargs: reply({"content": [row], "totalFound": 1})
    ) as http:
        listing = await smartrecruiters.fetcher.list_jobs(BOARD, http)
    assert listing.jobs[0].salary == "100,000 - 120,000 EUR"
    assert listing.jobs[0].is_remote is None
    assert listing.jobs[0].country_codes == []


@pytest.mark.parametrize("period", [None, "YEAR"])
async def test_pay_is_read_from_the_posting_page(period: str | None) -> None:
    pay = {"min": 120000, "max": 150000, "currency": "USD", "period": period}
    data = {"jobAd": {"sections": {"a": {"text": "Build."}}}, "compensation": pay}
    async with fake_site(lambda *args, **kwargs: reply(data)) as http:
        posting = await smartrecruiters.fetcher.fetch_posting(BOARD, URL, "1", http)
    expected = "$120,000 - $150,000 USD"
    assert posting.salary == (f"{expected} ({period})" if period else expected)


async def test_listing_a_board_opens_no_posting_pages() -> None:
    requested = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requested.append(url)
        return reply({"content": [job("1"), job("2")], "totalFound": 2})

    async with fake_site(answer) as http:
        await smartrecruiters.fetcher.list_jobs(BOARD, http)
    assert len(requested) == 1


def job(number: str) -> dict:
    return {
        "id": number,
        "name": "Developer",
        "releasedDate": "2026-12-20",
        "location": {"fullLocation": "Papaville, France", "country": "fr", "remote": True},
    }
