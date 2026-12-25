from functools import partial

from app.scrapers.base import Board, BoardListing, JobGone, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    format_salary_range,
    join_parts,
    join_places,
    read_source_id,
    require_description,
    salary_from_text,
    with_period,
)
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_object,
    read_rows,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import (
    PATH_SEGMENT,
    fetch_guarded_json,
    fetch_posting_page,
    require_match,
)
from app.scrapers.text import html_to_text, parse_date

# ADP sends at most 20 rows, whatever the page size asked for.
PAGE_SIZE = 20
API_URL = (
    "https://workforcenow.adp.com/mascsr/default/careercenter/public/events/staffing/v1/"
    "job-requisitions"
)
JOB_URL = "https://workforcenow.adp.com/mascsr/default/mdf/recruitment/recruitment.html"


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        return await walk_pages(partial(_load_page, http, board), board, delay=0.3)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        require_match(PATH_SEGMENT, source_id, "ADP job ID")
        detail_url = f"{API_URL}/{source_id}?cid={_client_id(board)}&lang=en_US"
        data = await fetch_posting_page(fetch_guarded_json, http, detail_url)
        return _parse_posting(read_object(data, board), source_id)


def _client_id(board: Board) -> str:
    return require_match(PATH_SEGMENT, board.board_id, "ADP board ID")


async def _load_page(http: HttpClient, board: Board, page: int) -> ListingPage:
    client_id = _client_id(board)
    # ADP counts $skip from 1, and answers 0 with one row less than a full page.
    url = f"{API_URL}?cid={client_id}&lang=en_US&$top={PAGE_SIZE}&$skip={page * PAGE_SIZE + 1}"
    data = await fetch_guarded_json(http, url)
    rows = read_rows(data, "jobRequisitions", board)
    total = read_total(read_object(data.get("meta"), board), "totalNumber", board)
    return build_page(rows, partial(_parse_job, client_id=client_id), board, total=total)


def _parse_job(row: dict, client_id: str) -> ListedJob:
    source_id = read_source_id(row.get("itemID"))
    return ListedJob(
        source_id=source_id,
        url=f"{JOB_URL}?cid={client_id}&selectedMenuKey=CareerCenter&jobId={source_id}",
        title=html_to_text(row.get("requisitionTitle")),
        location=_read_location(row),
        salary=_read_salary(row),
        posted_at=parse_date(row.get("postDate")),
    )


def _parse_posting(detail: dict, source_id: str) -> JobPosting:
    # For a job it no longer has, ADP answers 200 with only the empty lists.
    if "itemID" not in detail and detail.get("requisitionLocations") == []:
        raise JobGone(f"ADP posting removed: {source_id}")
    description = html_to_text(detail.get("requisitionDescription"))
    require_description(description, "ADP", source_id)
    return JobPosting(
        description,
        posted_at=parse_date(detail.get("postDate")),
        location=_read_location(detail),
        salary=_read_salary(detail) or salary_from_text(description),
    )


def _read_location(job: dict) -> str | None:
    return join_places(_read_place(place) for place in job.get("requisitionLocations") or [])


def _read_place(place: dict) -> str | None:
    address = place.get("address") or {}
    region = address.get("countrySubdivisionLevel1") or {}
    named = (place.get("nameCode") or {}).get("shortName")
    # The name often starts with an office code, so it only stands in for a missing city.
    if not address.get("cityName"):
        return named
    return join_parts(address["cityName"], region.get("codeValue"))


def _read_salary(job: dict) -> str | None:
    pay = job.get("payGradeRange") or {}
    low = pay.get("minimumRate") or {}
    high = pay.get("maximumRate") or {}
    salary = format_salary_range(
        low.get("amountValue"), high.get("amountValue"), low.get("currencyCode")
    )
    return with_period(salary, _read_pay_period(job))


def _read_pay_period(job: dict) -> str | None:
    for field in (job.get("customFieldGroup") or {}).get("codeFields") or []:
        if (field.get("nameCode") or {}).get("codeValue") == "SalaryType":
            return field.get("shortName")
    return None


fetcher = Fetcher()
