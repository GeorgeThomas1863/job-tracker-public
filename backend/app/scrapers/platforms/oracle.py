import re
from functools import partial
from urllib.parse import quote

from app.scrapers.base import Board, BoardListing, JobGone, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    collect_country_codes,
    join_places,
    parse_remote,
    read_source_id,
    require_description,
)
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_rows,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import (
    board_origin,
    fetch_json,
    fetch_posting_page,
    require_match,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

PAGE_SIZE = 25
SITE_NUMBER = re.compile(r"CX(?:_\d+)?")
DESCRIPTION_FIELDS = (
    "ExternalDescriptionStr",
    "ExternalQualificationsStr",
    "ExternalResponsibilitiesStr",
)


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        return await walk_pages(partial(_load_page, http, board), board)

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
    require_match(SITE_NUMBER, board.board_id, "Oracle site number")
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
    total = read_total(requisitions, "TotalJobsCount", board)
    return build_page(rows, partial(_parse_job, site_url=_site_url(board)), board, total=total)


def _parse_job(row: dict, site_url: str) -> ListedJob:
    source_id = read_source_id(row.get("Id"))
    others = row.get("secondaryLocations") or []
    names = [row.get("PrimaryLocation"), *(place.get("Name") for place in others)]
    countries = [row.get("PrimaryLocationCountry"), *(place.get("CountryCode") for place in others)]
    return ListedJob(
        source_id=source_id,
        url=f"{site_url}/job/{quote(source_id, safe='')}",
        title=html_to_text(row.get("Title")),
        department=optional_text(row.get("Department") or row.get("JobFamily")),
        location=join_places(names),
        country_codes=collect_country_codes(*countries),
        is_remote=parse_remote(row.get("WorkplaceType")),
        posted_at=parse_date(row.get("PostedDate")),
    )


def _parse_posting(detail: dict, source_id: str) -> JobPosting:
    sections = []
    for field in DESCRIPTION_FIELDS:
        sections.append(html_to_text(detail.get(field)))
    description = "\n".join(sections).strip()
    require_description(description, "Oracle", source_id)
    return JobPosting(
        description,
        posted_at=parse_date(detail.get("ExternalPostedStartDate")),
        location=optional_text(detail.get("PrimaryLocation")),
    )


fetcher = Fetcher()
