import logging
import re
from functools import partial

from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import join_places, require_description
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
    fetch_json,
    fetch_posting_page,
    post_json,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

PAGE_SIZE = 20
PAGE_DELAY = 0.5
# Large sites report this as their total and serve page 1 again past it (seen on NVIDIA).
LISTING_CAP = 2000
logger = logging.getLogger(__name__)


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        load_page = partial(_load_page, http, board)
        listing = await walk_pages(load_page, board, delay=PAGE_DELAY)
        _mark_capped_listing(listing, board)
        return listing

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        origin, _, site = _board_parts(board)
        path = url.removeprefix(f"{origin}/{site}")
        if not path.startswith("/job/"):
            raise BoardError(f"Invalid Workday posting URL: {url}")
        data = await fetch_posting_page(fetch_json, http, _api_url(board) + path)
        return _parse_posting(read_object(data, board), source_id)


def _board_parts(board: Board) -> tuple[str, str, str]:
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", board.board_id):
        raise BoardError(f"Invalid Workday board ID: {board.board_id}")
    tenant, site = board.board_id.split("/")
    return board_origin(board.host), tenant, site


def _api_url(board: Board) -> str:
    origin, tenant, site = _board_parts(board)
    return f"{origin}/wday/cxs/{tenant}/{site}"


async def _load_page(http: HttpClient, board: Board, page: int) -> ListingPage:
    body = {"appliedFacets": {}, "limit": PAGE_SIZE, "offset": page * PAGE_SIZE, "searchText": ""}
    data = await post_json(http, f"{_api_url(board)}/jobs", body)
    rows = read_rows(data, "jobPostings", board)
    # Only the first page carries the real total; later pages say 0.
    total = read_total(data, "total", board) if page == 0 else None
    origin, _, site = _board_parts(board)
    parse_job = partial(_parse_job, link_base=f"{origin}/{site}")
    return build_page(rows, parse_job, board, total=total)


def _parse_job(row: dict, link_base: str) -> ListedJob:
    path = row.get("externalPath")
    if not path:
        raise ValueError("missing externalPath")
    return ListedJob(
        source_id=_source_id(path),
        url=f"{link_base}{path}",
        title=html_to_text(row.get("title")),
        location=optional_text(row.get("locationsText")),
        posted_at=parse_date(row.get("postedOn")),
    )


def _source_id(path: str) -> str:
    requisition_id = path.rsplit("/", 1)[-1].partition("_")[2]
    return requisition_id or path


def _mark_capped_listing(listing: BoardListing, board: Board) -> None:
    if len(listing.jobs) >= LISTING_CAP:
        logger.warning("Workday board %s is cut off at %s jobs", board.board_id, LISTING_CAP)
        listing.is_complete = False


def _parse_posting(data: dict, source_id: str) -> JobPosting:
    # Workday answers 200 without jobPostingInfo for a posting that has been taken down.
    info = data.get("jobPostingInfo")
    if not info:
        raise JobGone(f"Workday posting removed: {source_id}")
    description = html_to_text(info.get("jobDescription"))
    require_description(description, "Workday", source_id)
    return JobPosting(
        description,
        posted_at=parse_date(info.get("startDate")),
        location=join_places([info.get("location"), *(info.get("additionalLocations") or [])]),
    )


fetcher = Fetcher()
