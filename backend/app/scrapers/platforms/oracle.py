import re
from functools import partial
from urllib.parse import quote

from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import parse_country_codes, parse_remote, read_source_id
from app.scrapers.platforms.listings import (
    ListingPage,
    parse_rows,
    read_rows,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import board_origin, fetch_json, fetch_posting_page
from app.scrapers.text import html_to_text, optional_text, parse_date

PAGE_SIZE = 25
DESCRIPTION_FIELDS = (
    "ExternalDescriptionStr",
    "ExternalQualificationsStr",
    "ExternalResponsibilitiesStr",
)


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        load_page = partial(_load_page, http, board)
        return await walk_pages(load_page)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        detail_url = (
            f"{_api_url(board)}/recruitingCEJobRequisitionDetails?expand=all&onlyData=true"
            f"&finder=ById;Id=%22{quote(source_id, safe='')}%22,siteNumber={board.board_id}"
        )
        data = await fetch_posting_page(fetch_json, http, detail_url)
        items = read_rows(data, "items", board)
        if not items:
            raise JobGone(f"Oracle posting removed: {source_id}")
        return _parse_posting(items[0], source_id)


def _api_url(board: Board) -> str:
    if not re.fullmatch(r"CX(?:_\d+)?", board.board_id):
        raise BoardError(f"Invalid Oracle site number: {board.board_id}")
    return f"{board_origin(board.host)}/hcmRestApi/resources/latest"


def _site_url(board: Board) -> str:
    return f"{board_origin(board.host)}/hcmUI/CandidateExperience/en/sites/{board.board_id}"


async def _load_page(http: HttpClient, board: Board, page: int) -> ListingPage:
    # Without the expand part Oracle leaves requisitionList out of the answer.
    url = (
        f"{_api_url(board)}/recruitingCEJobRequisitions?onlyData=true"
        "&expand=requisitionList.secondaryLocations"
        f"&finder=findReqs;siteNumber={board.board_id},sortBy=POSTING_DATES_DESC,"
        f"limit={PAGE_SIZE},offset={page * PAGE_SIZE}"
    )
    items = read_rows(await fetch_json(http, url), "items", board)
    requisitions = items[0] if items else None
    rows = read_rows(requisitions, "requisitionList", board)
    jobs = parse_rows(rows, partial(_parse_job, site_url=_site_url(board)), board)
    total = read_total(requisitions, "TotalJobsCount", board)
    return ListingPage(jobs, total, unusable=len(rows) - len(jobs))


def _parse_job(row: dict, site_url: str) -> ListedJob:
    source_id = read_source_id(row.get("Id"))
    return ListedJob(
        source_id=source_id,
        url=f"{site_url}/job/{quote(source_id, safe='')}",
        title=html_to_text(row.get("Title")),
        department=optional_text(row.get("Department") or row.get("JobFamily")),
        location=optional_text(row.get("PrimaryLocation")),
        country_codes=parse_country_codes(row.get("PrimaryLocationCountry")),
        is_remote=parse_remote(row.get("WorkplaceType")),
        posted_at=parse_date(row.get("PostedDate")),
    )


def _parse_posting(detail: dict, source_id: str) -> JobPosting:
    sections = []
    for field in DESCRIPTION_FIELDS:
        sections.append(html_to_text(detail.get(field)))
    description = "\n".join(sections).strip()
    if not description:
        raise BoardError(f"Missing Oracle description: {source_id}")
    return JobPosting(
        description,
        posted_at=parse_date(detail.get("ExternalPostedStartDate")),
        location=optional_text(detail.get("PrimaryLocation")),
    )


fetcher = Fetcher()
