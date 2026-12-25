"""Reads careers sites built on iCIMS's Jibe, which list whole jobs at /api/jobs."""

from functools import partial
from urllib.parse import quote, urlencode

from app.scrapers.base import Board, BoardError, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    format_salary_range,
    join_html,
    join_parts,
    parse_country_codes,
    parse_remote,
    read_source_id,
    salary_from_text,
)
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_object,
    read_rows,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import board_origin, fetch_json
from app.scrapers.text import html_to_text, optional_text, parse_date

PAGE_SIZE = 100
TAG_FIELDS = ("tags1", "tags2", "tags3", "tags4", "tags5", "tags6")


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        if not board.host:
            raise BoardError(f"{board.platform} {board.board_id}: missing host")
        return await walk_pages(partial(_load_page, http, board), board, every_row_required=True)


async def _load_page(http: HttpClient, board: Board, page: int) -> ListingPage:
    origin = board_origin(board.host)
    params = {"page": page + 1, "limit": PAGE_SIZE}
    data = read_object(await fetch_json(http, f"{origin}/api/jobs", params=params), board)
    rows = read_rows(data, "jobs", board)
    total = read_total(data, "totalCount", board)
    return build_page(rows, partial(_parse_job, origin=origin), board, total=total)


def _parse_job(row: dict, origin: str) -> ListedJob:
    job = row["data"]
    slug = read_source_id(job.get("slug"))
    description = join_html(
        [job.get("description"), job.get("qualifications"), job.get("responsibilities")]
    )
    pay = format_salary_range(job.get("salary_min_value"), job.get("salary_max_value"))
    return ListedJob(
        source_id=read_source_id(job.get("req_id") or slug),
        url=_job_url(origin, slug, job.get("language")),
        title=html_to_text(job.get("title")),
        department=_read_department(job),
        location=_read_location(job),
        country_codes=parse_country_codes(job.get("country_code") or job.get("country")),
        is_remote=_read_remote(job),
        salary=pay or salary_from_text(description),
        posted_at=parse_date(job.get("posted_date")),
        description=description,
    )


def _job_url(origin: str, slug: str, language: str | None) -> str:
    url = f"{origin}/jobs/{quote(slug, safe='')}"
    return f"{url}?{urlencode({'lang': language})}" if language else url


def _read_department(job: dict) -> str | None:
    categories = job.get("categories") or [{}]
    return optional_text(job.get("department")) or optional_text(categories[0].get("name"))


def _read_location(job: dict) -> str | None:
    named = optional_text(job.get("full_location") or job.get("location_name"))
    return named or join_parts(job.get("city"), job.get("state"), job.get("country"))


def _read_remote(job: dict) -> bool | None:
    """Sites put the workplace in one of their free tag fields."""
    for field in TAG_FIELDS:
        for tag in job.get(field) or []:
            is_remote = parse_remote(tag)
            if is_remote is not None:
                return is_remote
    return None
