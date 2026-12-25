import re
from dataclasses import dataclass
from urllib.parse import quote

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    collect_country_codes,
    format_salary_range,
    join_html,
    join_places,
    parse_remote,
    read_source_id,
    require_description,
    with_period,
)
from app.scrapers.platforms.html_boards import read_next_page_props
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_object,
    read_rows,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import (
    fetch_guarded_html,
    fetch_guarded_json,
    fetch_posting_page,
    is_on_host,
    require_match,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

PAGE_SIZE = 50
ORIGIN = "https://ats.rippling.com"
SLUG = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]*")


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        pages = Pages(http, board, _api_url(board))
        # One job comes as one row for each of its locations.
        return await walk_pages(pages.load_page, board, merge=_merge_locations)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        _api_url(board)
        detail_url = f"{ORIGIN}/{board.board_id}/jobs/{quote(_job_id(source_id), safe='')}"
        html = await fetch_posting_page(fetch_guarded_html, http, detail_url)
        return _parse_posting(html, board, source_id)


@dataclass
class Pages:
    """One walk through a board, whose page count must hold still."""

    http: HttpClient
    board: Board
    api_url: str
    page_count: int | None = None

    async def load_page(self, number: int) -> ListingPage:
        url = f"{self.api_url}?page={number}&pageSize={PAGE_SIZE}"
        data = read_object(await fetch_guarded_json(self.http, url), self.board)
        rows = read_rows(data, "items", self.board)
        page_count = _read_page_count(data, self.board)
        if self.page_count is not None and self.page_count != page_count:
            raise BoardError(f"Rippling {self.board.board_id}: page count changed during listing")
        self.page_count = page_count
        return build_page(
            rows,
            _parse_job,
            self.board,
            total=read_total(data, "totalItems", self.board),
            has_next=number + 1 < page_count,
        )


def _api_url(board: Board) -> str:
    slug = require_match(SLUG, board.board_id, "Rippling board ID")
    return f"{ORIGIN}/api/v2/board/{slug}/jobs"


def _read_page_count(data: dict, board: Board) -> int:
    pages = read_total(data, "totalPages", board)
    if pages is None or isinstance(pages, bool) or pages < 0:
        raise BoardError(f"Rippling {board.board_id}: invalid page count {pages!r}")
    return pages


def _parse_job(row: dict) -> ListedJob:
    source_id = read_source_id(row.get("id"))
    url = row.get("url")
    if not isinstance(url, str) or not is_on_host(url, ORIGIN):
        raise ValueError(f"invalid Rippling job link: {url!r}")
    locations = row.get("locations") or []
    location = locations[0] if locations else {}
    return ListedJob(
        source_id=source_id,
        url=url,
        title=html_to_text(row.get("name")),
        department=optional_text((row.get("department") or {}).get("name")),
        location=join_places(optional_text(place.get("name")) for place in locations),
        country_codes=collect_country_codes(
            *[place.get("countryCode") or place.get("country") for place in locations]
        ),
        is_remote=parse_remote(location.get("workplaceType")),
    )


def _merge_locations(job: ListedJob, other: ListedJob) -> None:
    names = (job.location or "").split("; ") + (other.location or "").split("; ")
    job.location = join_places(names)
    job.country_codes = sorted(set(job.country_codes + other.country_codes))
    if job.is_remote != other.is_remote:
        job.is_remote = None


def _job_id(value: str) -> str:
    return require_match(SLUG, read_source_id(value), "Rippling job ID")


def _parse_posting(html: str, board: Board, source_id: str) -> JobPosting:
    detail = _read_job_post(html, board, source_id)
    sections = read_object(detail.get("description"), board)
    description = join_html([sections.get("role"), sections.get("company")])
    require_description(description, "Rippling", source_id)
    return JobPosting(
        description,
        posted_at=parse_date(detail.get("createdOn")),
        location=join_places(detail.get("workLocations") or []),
        salary=_salary(detail.get("payRangeDetails") or []),
    )


def _read_job_post(html: str, board: Board, source_id: str) -> dict:
    url = f"{ORIGIN}/{board.board_id}/jobs/{source_id}"
    page = read_next_page_props(html, url, board)
    api = read_object(page.get("apiData"), board)
    return read_object(api.get("jobPost"), board)


def _salary(ranges: list) -> str | None:
    """One line for each place the posting gives pay for."""
    lines = []
    for pay in ranges:
        amount = format_salary_range(
            pay.get("rangeStart"), pay.get("rangeEnd"), pay.get("currency")
        )
        if amount:
            place = f"{pay['location']}: " if pay.get("location") else ""
            lines.append(place + with_period(amount, pay.get("frequency")))
    return "\n".join(lines) or None


fetcher = Fetcher()
