from functools import partial
from urllib.parse import quote

from app.scrapers.base import Board, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    format_salary_range,
    join_html,
    join_parts,
    parse_country_codes,
    parse_remote,
    read_source_id,
    require_description,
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
    fetch_json,
    fetch_posting_page,
    require_match,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

PAGE_SIZE = 100


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        return await walk_pages(partial(_load_page, http, board), board)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        detail_url = f"{_api_url(board)}/{quote(source_id, safe='')}"
        data = read_object(await fetch_posting_page(fetch_json, http, detail_url), board)
        return _parse_posting(data, source_id)


def _api_url(board: Board) -> str:
    company = require_match(PATH_SEGMENT, board.board_id, "SmartRecruiters company")
    return f"https://api.smartrecruiters.com/v1/companies/{company}/postings"


async def _load_page(http: HttpClient, board: Board, page: int) -> ListingPage:
    url = f"{_api_url(board)}?limit={PAGE_SIZE}&offset={page * PAGE_SIZE}"
    data = await fetch_json(http, url)
    rows = read_rows(data, "content", board)
    total = read_total(data, "totalFound", board)
    return build_page(rows, partial(_parse_job, board=board), board, total=total)


def _parse_job(row: dict, board: Board) -> ListedJob:
    source_id = read_source_id(row.get("id"))
    location = row.get("location") or {}
    return ListedJob(
        source_id=source_id,
        url=f"https://jobs.smartrecruiters.com/{board.board_id}/{quote(source_id, safe='')}",
        title=html_to_text(row.get("name")),
        department=optional_text((row.get("department") or {}).get("label")),
        location=_location_text(location),
        country_codes=parse_country_codes(location.get("country")),
        is_remote=parse_remote(location.get("remote")),
        salary=_salary_text(row.get("compensation") or {}),
        posted_at=parse_date(row.get("releasedDate")),
    )


def _parse_posting(data: dict, source_id: str) -> JobPosting:
    sections = (data.get("jobAd") or {}).get("sections") or {}
    parts = []
    for section in sections.values():
        if isinstance(section, dict):
            parts.append(section.get("text"))
    description = join_html(parts)
    require_description(description, "SmartRecruiters", source_id)
    return JobPosting(
        description,
        posted_at=parse_date(data.get("releasedDate")),
        location=_location_text(data.get("location") or {}),
        salary=_salary_text(data.get("compensation") or {}),
    )


def _salary_text(pay: dict) -> str | None:
    salary = format_salary_range(pay.get("min"), pay.get("max"), pay.get("currency"))
    return with_period(salary, pay.get("period"))


def _location_text(location: dict) -> str | None:
    if location.get("fullLocation"):
        return optional_text(location["fullLocation"])
    return join_parts(location.get("city"), location.get("region"), location.get("country"))


fetcher = Fetcher()
