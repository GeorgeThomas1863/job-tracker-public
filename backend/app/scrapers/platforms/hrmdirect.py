"""HRM Direct boards, which its owner ClearCompany now serves from its own careers site."""

import re
from functools import partial

from app.scrapers.base import Board, BoardError, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import collect_country_codes, read_source_id
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_rows,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import (
    PATH_SEGMENT,
    fetch_guarded_html,
    fetch_guarded_json,
    require_match,
)
from app.scrapers.text import html_to_text, optional_text

CAREERS_SITE = "https://apply.clearcompany.com"
API = "https://careers-api.clearcompany.com/v1"
PAGE_SIZE = 100
SITE_ID = re.compile(r'data-site-id="([0-9a-fA-F-]{36})"')


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        page_url = _careers_page(board)
        site_id = _read_site_id(await fetch_guarded_html(http, page_url), page_url)
        return await walk_pages(partial(_load_page, http, board, site_id), board)


def _careers_page(board: Board) -> str:
    board_id = require_match(PATH_SEGMENT, board.board_id, "HRM Direct board ID")
    return f"{CAREERS_SITE}/{board_id}"


def _read_site_id(html: str, url: str) -> str:
    match = SITE_ID.search(html)
    if match is None:
        raise BoardError(f"Missing careers site ID (blocked or unsupported page): {url}")
    return match[1]


async def _load_page(http: HttpClient, board: Board, site_id: str, page: int) -> ListingPage:
    url = f"{API}/{site_id}?pageIndex={page}&pageSize={PAGE_SIZE}"
    data = await fetch_guarded_json(http, url)
    rows = read_rows(data, "results", board)
    parse_job = partial(_parse_job, page_url=_careers_page(board))
    return build_page(rows, parse_job, board, total=read_total(data, "totalCount", board))


def _parse_job(row: dict, page_url: str) -> ListedJob:
    source_id = read_source_id(row.get("id"))
    countries = [place.get("country") for place in row.get("locations") or []]
    return ListedJob(
        source_id=source_id,
        url=f"{page_url}?jobId={source_id}",
        title=html_to_text(row.get("positionTitle")),
        department=optional_text(row.get("departmentName")),
        location=optional_text(row.get("location")),
        country_codes=collect_country_codes(*countries),
        description=optional_text(row.get("description")),
    )


fetcher = Fetcher()
