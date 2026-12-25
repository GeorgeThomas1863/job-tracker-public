import re
from dataclasses import dataclass
from functools import partial
from urllib.parse import quote

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    collect_country_codes,
    format_salary_range,
    join_parts,
    join_places,
    read_source_id,
    require_description,
    with_period,
)
from app.scrapers.platforms.html_boards import read_script_object
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_object,
    read_rows,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import (
    board_origin,
    fetch_guarded_html,
    fetch_guarded_json,
    fetch_posting_page,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

PAGE_SIZE = 50
HOST_PATTERN = re.compile(r"[a-z0-9-]+\.(?:ultipro\.(?:com|ca)|rec\.pro\.ukg\.net)", re.IGNORECASE)
BOARD_PATTERN = re.compile(
    r"([A-Za-z0-9_-]+)/([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})"
)


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        search = Search(http, board, _board_url(board))
        return await walk_pages(search.load_page, board, delay=0.5)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        url = _posting_url(_board_url(board), source_id)
        html = await fetch_posting_page(fetch_guarded_html, http, url)
        detail = read_script_object(html, r"CandidateOpportunityDetail\s*\(\s*", url)
        description = html_to_text(detail.get("Description"))
        require_description(description, "UKG", url)
        return JobPosting(
            description, parse_date(detail.get("PostedDate")), _location(detail), _salary(detail)
        )


@dataclass
class Search:
    """One walk through a board, which is asked for by the number of jobs already sent."""

    http: HttpClient
    board: Board
    base: str
    offset: int = 0

    async def load_page(self, number: int) -> ListingPage:
        url = f"{self.base}/JobBoardView/LoadSearchResults"
        data = await fetch_guarded_json(
            self.http, url, method="POST", json=_search_body(self.offset)
        )
        data = read_object(data, self.board)
        rows = read_rows(data, "opportunities", self.board)
        self.offset += len(rows)
        total = read_total(data, "totalCount", self.board)
        return build_page(rows, partial(_parse_job, base=self.base), self.board, total=total)


def _board_url(board: Board) -> str:
    match = BOARD_PATTERN.fullmatch(board.board_id)
    host = board.host or "recruiting.ultipro.com"
    if not match or not HOST_PATTERN.fullmatch(host):
        raise BoardError(f"Invalid UKG board: {board.board_id} on {host}")
    return f"{board_origin(host)}/{match[1]}/JobBoard/{match[2]}"


def _search_body(offset: int) -> dict:
    return {
        "opportunitySearch": {
            "Top": PAGE_SIZE,
            "Skip": offset,
            "QueryString": "",
            "OrderBy": [
                {"Value": "postedDateDesc", "PropertyName": "PostedDate", "Ascending": False}
            ],
            "Filters": [],
        },
        "matchCriteria": {
            "PreferredJobs": [],
            "Educations": [],
            "LicenseAndCertifications": [],
            "Skills": [],
            "hasNoLicenses": False,
            "SkippedSkills": [],
        },
    }


def _parse_job(row: dict, base: str) -> ListedJob:
    source_id = read_source_id(row.get("Id"))
    return ListedJob(
        source_id=source_id,
        url=_posting_url(base, source_id),
        title=html_to_text(row.get("Title")),
        department=optional_text(row.get("JobCategoryName")),
        location=_location(row),
        country_codes=_countries(row),
        is_remote=True if row.get("JobLocationType") == 2 else None,
        salary=_salary(row),
        posted_at=parse_date(row.get("PostedDate")),
    )


def _posting_url(base: str, source_id: str) -> str:
    return f"{base}/OpportunityDetail?opportunityId={quote(source_id, safe='')}"


def _location(row: dict) -> str | None:
    names = []
    for place in row.get("Locations") or []:
        address = place.get("Address") or {}
        names.append(join_parts(address.get("City"), (address.get("State") or {}).get("Code")))
    return join_places(names)


def _countries(row: dict) -> list[str]:
    countries = []
    for place in row.get("Locations") or []:
        country = (place.get("Address") or {}).get("Country") or {}
        value = country.get("Code") or country.get("Name") if isinstance(country, dict) else country
        countries.append(value)
    return collect_country_codes(*countries)


def _salary(row: dict) -> str | None:
    pay = row.get("PayRange") or {}
    currency = row.get("CompensationCurrencyCode") or row.get("PayRangeCurrencyCode")
    annual = format_salary_range(
        row.get("CompensationAnnualMinimum") or pay.get("PayRangeMinimum"),
        row.get("CompensationAnnualMaximum") or pay.get("PayRangeMaximum"),
        currency,
    )
    if annual:
        return with_period(annual, "annual")
    hourly = format_salary_range(
        row.get("CompensationHourlyMinimum"), row.get("CompensationHourlyMaximum"), currency
    )
    return with_period(hourly, "hourly")


fetcher = Fetcher()
