"""Taleo Business Edition. The board ID is ORG/site and the host ends in a zone."""

from functools import partial
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup, Tag

from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.embedded_job import find_embedded_job, read_embedded_posting
from app.scrapers.platforms.html_boards import read_job_link
from app.scrapers.platforms.listings import ListingPage, build_page, walk_pages
from app.scrapers.platforms.requesting import (
    PATH_SEGMENT,
    board_origin,
    fetch_guarded_html,
    fetch_posting_page,
    require_on_host,
)
from app.scrapers.text import html_to_text, optional_text

DOMAIN = ".tbe.taleo.net"
# Fixed by the platform.
PAGE_SIZE = 10
PAGE_DELAY = 0.3
REMOVED_NOTICE = "job has moved or is no longer available"


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        return await walk_pages(partial(_load_page, http, board), board, delay=PAGE_DELAY)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        require_on_host(url, _board_origin(board))
        fetch = partial(fetch_guarded_html, discard_cookies=True)
        html = await fetch_posting_page(fetch, http, url)
        if not find_embedded_job(html) and REMOVED_NOTICE in html_to_text(html):
            raise JobGone(f"Posting is no longer available: {url}")
        return read_embedded_posting(html, url)


def _board_origin(board: Board) -> str:
    domain = (board.host or "").partition("/")[0]
    if not domain.endswith(DOMAIN):
        raise BoardError(f"Invalid Taleo Business Edition host: {board.host!r}")
    return board_origin(domain)


def _search_url(board: Board) -> str:
    zone = (board.host or "").partition("/")[2]
    org, _, site = board.board_id.partition("/")
    if not PATH_SEGMENT.fullmatch(zone):
        raise BoardError(f"Invalid Taleo Business Edition zone in host: {board.host!r}")
    if not PATH_SEGMENT.fullmatch(org) or not PATH_SEGMENT.fullmatch(site):
        raise BoardError(f"Invalid Taleo Business Edition board ID: {board.board_id!r}")
    return f"{_board_origin(board)}/{zone}/ats/careers/v2/searchResults?org={org}&cws={site}"


async def _load_page(http: HttpClient, board: Board, page: int) -> ListingPage:
    # Companies share a host, so no cookie is kept: org and cws in the address are enough.
    url = _search_url(board) + (f"&rowFrom={page * PAGE_SIZE}" if page else "")
    html = await fetch_guarded_html(http, url, discard_cookies=True)
    soup = BeautifulSoup(html, "html.parser")
    rows = soup.select(".oracletaleocwsv2-accordion-head-info")
    # A page past the first was promised jobs; only a first page may show none.
    if not rows and (page or not soup.select_one(".oracletaleocwsv2-accordion")):
        raise BoardError(f"Unrecognized or blocked Taleo job list: {url}")
    parse_job = partial(
        _parse_job, origin=_board_origin(board), location_column=_find_location_column(soup)
    )
    has_next = soup.select_one("a.jscroll-next") is not None
    return build_page(rows, parse_job, board, has_next=has_next)


def _find_location_column(soup: BeautifulSoup) -> int | None:
    """Each company picks its columns; the sort menu names them in row order."""
    for index, option in enumerate(soup.select("select.orderbyPicker option")):
        if option.get_text(strip=True).lower() == "location":
            return index
    return None


def _parse_job(row: Tag, origin: str, location_column: int | None) -> ListedJob:
    link = row.select_one("a.viewJobLink")
    url = read_job_link(link, origin)
    source_id = parse_qs(urlsplit(url).query).get("rid", [""])[0]
    if not source_id.isdigit():
        raise ValueError(f"invalid Taleo job link: {url}")
    return ListedJob(
        source_id=source_id,
        url=url,
        title=html_to_text(str(link)),
        location=_read_column(row, location_column),
    )


def _read_column(row: Tag, column: int | None) -> str | None:
    cells = row.find_all(recursive=False)
    if column is None or column >= len(cells):
        return None
    return optional_text(str(cells[column]))


fetcher = Fetcher()
