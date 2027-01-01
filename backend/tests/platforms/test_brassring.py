import html
import json
from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Headers, Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting
from app.scrapers.platforms import brassring

BOARD = Board(Platform.brassring, "100_200")
ORIGIN = "https://sjobs.brassring.com"
JOB_URL = f"{ORIGIN}/TGnewUI/Search/home/HomeWithPreLoad?partnerid=100&siteid=200&jobid=1"
FACETS = [
    {"Name": "formtext2", "Description": "City"},
    {"Name": "formtext3", "Description": "Function Category"},
    {"Name": "formtext4", "Description": "Country"},
]


@pytest.fixture(autouse=True)
def no_pause(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(brassring, "PAGE_DELAY", 0)


async def test_every_page_is_searched_with_the_boards_own_session() -> None:
    requests = []

    listing = await list_jobs(site(total=51, requests=requests))

    assert len(listing.jobs) == 51
    assert listing.is_complete
    searches = requests[1:]
    assert [kwargs["json"].get("pageNumber") for kwargs in searches] == [None, 1, 2]
    assert searches[-1]["headers"]["Cookie"] == "tg_session=abc; tg_rft=def"
    assert searches[-1]["headers"]["RFT"] == "token"
    assert searches[-1]["json"]["encryptedSessionValue"] == "session-value"


async def test_no_answer_reaches_the_shared_cookie_jar() -> None:
    requests = []

    await list_jobs(site(total=1, requests=requests))
    await fetch_posting(posting_page(), requests=requests)

    assert all(kwargs["discard_cookies"] for kwargs in requests)


async def test_a_row_gives_the_fields_the_site_shows() -> None:
    job = (await list_jobs(site(total=1))).jobs[0]

    assert (job.source_id, job.url, job.title) == ("1", JOB_URL, "Engineer 1")
    assert job.department == "Research"
    assert job.location == "Uniformby, Norway"
    assert job.country_codes == ["NO"]
    assert job.posted_at is None


async def test_a_search_that_gives_nothing_on_a_board_with_jobs_is_an_error() -> None:
    with pytest.raises(BoardError, match="100_200"):
        await list_jobs(site(total=0, home_total=12))


async def test_an_empty_board_is_not_reported_as_complete() -> None:
    listing = await list_jobs(site(total=0, home_total=0))

    assert not listing.jobs
    assert not listing.is_complete


async def test_rows_repeated_between_pages_leave_the_listing_incomplete() -> None:
    listing = await list_jobs(site(total=51, repeat_on_page_two=True))

    assert not listing.is_complete


@pytest.mark.parametrize(("body", "status"), [("<html>Checking</html>", 200), ("", 403)])
async def test_a_blocked_home_page_fails_the_board(body: str, status: int) -> None:
    with pytest.raises(BoardError):
        await list_jobs(lambda *args, **kwargs: reply(body, status))


async def test_a_posting_joins_its_labelled_fields() -> None:
    posting = await fetch_posting(posting_page())

    assert posting.description == "Summary: Build radios.\nPay Range Low: 45,000\n" + (
        "Pay Range High: 67,125"
    )
    assert posting.salary == "$45,000 - $67,125"
    assert posting.posted_at == datetime(2026, 12, 1, tzinfo=UTC)


async def test_a_posting_without_details_for_the_job_is_gone() -> None:
    with pytest.raises(JobGone):
        await fetch_posting(page_with("preLoadJSON", {"Jobdetails": None, "JobId": "1"}))


@pytest.mark.parametrize(
    "body",
    [
        "<html>Checking</html>",
        {"Jobdetails": None, "JobId": "1", "SolarErrorOccurred": "True"},
        {"Jobdetails": None, "JobId": "2"},
    ],
)
async def test_a_failure_is_not_mistaken_for_removal(body: str | dict) -> None:
    page = body if isinstance(body, str) else page_with("preLoadJSON", body)
    with pytest.raises(BoardError) as error:
        await fetch_posting(page)
    assert not isinstance(error.value, JobGone)


async def list_jobs(answer) -> BoardListing:
    async with fake_site(answer) as http:
        return await brassring.fetcher.list_jobs(BOARD, http)


async def fetch_posting(body: str, requests: list | None = None) -> JobPosting:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if requests is not None:
            requests.append(kwargs)
        return reply(body)

    async with fake_site(answer) as http:
        return await brassring.fetcher.fetch_posting(BOARD, JOB_URL, "1", http)


def site(
    total: int,
    home_total: int | None = None,
    requests: list | None = None,
    repeat_on_page_two: bool = False,
):
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if requests is not None:
            requests.append(kwargs)
        if method == "GET":
            return home_page(total if home_total is None else home_total)
        if url.endswith("MatchedJobs"):
            return reply({"Facets": {"Facet": FACETS}})
        first = (kwargs["json"]["pageNumber"] - 1) * 50 + 1
        if repeat_on_page_two and first > 1:
            first = 1
        rows = [row(number) for number in range(first, min(first + 50, total + 1))]
        return reply({"JobsCount": total, "Jobs": {"Job": rows}})

    return answer


def home_page(total: int) -> Response:
    shown = ["formtext2", "formtext3", "formtext5", "department", "autoreq"]
    search = {"TotalCount": total, "JobFieldsToDisplay": {"Position3": shown}}
    body = page_with("searchResults", search) + (
        '<input id="CookieValue" value="session-value">'
        '<input name="__RequestVerificationToken" value="token">'
    )
    response = reply(body)
    response.headers = Headers(
        [("set-cookie", "tg_session=abc; path=/; Partitioned"), ("set-cookie", "tg_rft=def")]
    )
    return response


def page_with(element_id: str, data: dict) -> str:
    return f'<input id="{element_id}" value="{html.escape(json.dumps(data))}">'


def row(number: int) -> dict:
    values = {
        "reqid": str(number),
        "jobtitle": f"Engineer {number}",
        "department": "Research",
        "formtext2": "Uniformby",
        "formtext3": "Science",
        "formtext4": "Norway ",
        "formtext5": "Norway",
    }
    return {
        "Link": JOB_URL.replace("jobid=1", f"jobid={number}"),
        "Questions": [{"QuestionName": name, "Value": value} for name, value in values.items()],
    }


def posting_page() -> str:
    answers = [
        ("", "Engineer 1"),
        ("Summary", "<p>Build radios.</p>"),
        ("Pay Range Low", "45,000"),
        ("Pay Range High", "67,125"),
    ]
    questions = [{"QuestionName": name, "AnswerValue": value} for name, value in answers]
    posted = '<script type="application/ld+json">'
    posted += '{"@type": "JobPosting", "datePosted": "2026-12-01"}</script>'
    return page_with(
        "preLoadJSON",
        {
            "Jobdetails": {"JobDetailQuestions": questions},
            "googlejobsMappingfielddataJson": posted,
        },
    )
