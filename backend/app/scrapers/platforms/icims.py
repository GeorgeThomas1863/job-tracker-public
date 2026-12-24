import logging
from functools import partial

from app.scrapers.base import Board, BoardError, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    format_salary_range,
    join_html,
    parse_country_codes,
    read_source_id,
    salary_from_text,
)
from app.scrapers.platforms.listings import build_listing, read_rows, read_total
from app.scrapers.platforms.requesting import board_origin, fetch_json
from app.scrapers.text import html_to_text, optional_text, parse_date

logger = logging.getLogger(__name__)


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        if not board.host:
            raise BoardError(f"iCIMS {board.board_id}: missing host")
        rows, total, every_page_loaded = await fetch_rows(board, http)
        listing = build_listing(rows, partial(parse_job, host=board.host), board, total)
        listing.is_complete = listing.is_complete and every_page_loaded
        return listing


async def fetch_rows(board: Board, http: HttpClient) -> tuple[list, int | None, bool]:
    url = f"{board_origin(board.host)}/api/jobs"
    rows: list = []
    total = None
    seen_ids: set[str] = set()
    page = 1
    while True:
        try:
            data = await fetch_json(http, url, params={"page": page})
        except BoardError:
            if page == 1:
                raise
            logger.exception("iCIMS %s: stopped at page %s", board.board_id, page)
            return rows, total, False
        page_rows = read_rows(data, "jobs", board)
        page_ids = {_row_id(row) for row in page_rows}
        if page_rows and page_ids <= seen_ids:
            logger.warning("iCIMS %s: page %s brought no new jobs", board.board_id, page)
            return rows, total, False
        seen_ids |= page_ids
        rows.extend(page_rows)
        reported = read_total(data, "totalCount", board)
        if reported is not None:
            total = max(total or 0, reported)
        if not page_rows or (total is not None and len(rows) >= total):
            return rows, total, True
        page += 1


def _row_id(row: object) -> str:
    fields = row.get("data") if isinstance(row, dict) else None
    if not isinstance(fields, dict):
        return repr(row)
    return str(fields.get("req_id") or fields.get("slug"))


def parse_job(row: dict, host: str) -> ListedJob:
    job = row["data"]
    slug = read_source_id(job.get("slug"))
    location = optional_text(job.get("full_location") or job.get("location_name"))
    description = join_html(
        [job.get("description"), job.get("qualifications"), job.get("responsibilities")]
    )
    pay = format_salary_range(job.get("salary_min_value"), job.get("salary_max_value"))
    return ListedJob(
        source_id=read_source_id(job.get("req_id") or slug),
        url=f"https://{host}/jobs/{slug}",
        title=html_to_text(job.get("title")),
        department=optional_text(job.get("department")),
        location=location,
        country_codes=parse_country_codes(job.get("country_code") or job.get("country")),
        salary=pay or salary_from_text(description),
        posted_at=parse_date(job.get("posted_date")),
        description=description,
    )


fetcher = Fetcher()
