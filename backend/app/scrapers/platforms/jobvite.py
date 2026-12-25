import re
from dataclasses import replace
from functools import partial
from urllib.parse import urlsplit

from bs4 import BeautifulSoup, Tag

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.html_boards import (
    EVERY_TOTAL,
    read_html_posting,
    read_job_link,
    read_total_in_text,
    select_text,
)
from app.scrapers.platforms.listings import ListingPage, build_page, walk_pages
from app.scrapers.platforms.requesting import (
    fetch_guarded_html,
    fetch_posting_page,
    require_match,
    require_on_host,
)
from app.scrapers.text import html_to_text

ORIGIN = "https://jobs.jobvite.com"
SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        base = _board_url(board)
        html = await _fetch_page(http, f"{base}/jobs")
        if _has_jobs(html):
            return await walk_pages(partial(_load_jobs_page, http, board, html), board)
        return await walk_pages(partial(_load_search_page, http, board), board, delay=0.15)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        base = _board_url(board)
        require_on_host(url, base)
        if not urlsplit(url).path.startswith(f"/{board.board_id}/job/"):
            raise BoardError(f"Invalid Jobvite posting URL: {url}")
        fetch = partial(_fetch_page, gone_path=f"/{board.board_id}/jobs")
        html = await fetch_posting_page(fetch, http, url)
        return read_html_posting(html, url, ".jv-job-detail-description")


def _board_url(board: Board) -> str:
    board_id = require_match(SLUG, board.board_id, "Jobvite board ID")
    return f"{ORIGIN}/{board_id}"


async def _fetch_page(http: HttpClient, url: str, gone_path: str | None = None) -> str:
    return await fetch_guarded_html(http, url, follow_same_host=True, gone_path=gone_path)


def _has_jobs(html: str) -> bool:
    return BeautifulSoup(html, "html.parser").select_one(".jv-job-list-name") is not None


async def _load_jobs_page(
    http: HttpClient, board: Board, first_html: str, page: int
) -> ListingPage:
    html = first_html
    if page:
        html = await _fetch_page(http, f"{_board_url(board)}/jobs?page={page + 1}")
    parsed = _parse_page(html, board)
    if page == 0 and not _has_paging(html) and parsed.total is None:
        return replace(parsed, has_next=False)
    return parsed


def _has_paging(html: str) -> bool:
    return BeautifulSoup(html, "html.parser").select_one('a[href*="page="]') is not None


async def _load_search_page(http: HttpClient, board: Board, page: int) -> ListingPage:
    url = f"{_board_url(board)}/search?nl=1&page={page + 1}"
    return _parse_page(await _fetch_page(http, url), board)


def _parse_page(html: str, board: Board) -> ListingPage:
    soup = BeautifulSoup(html, "html.parser")
    rows = soup.select(".jv-job-list-name")
    if not rows and not re.search(
        r"^no (?:jobs|open positions|openings)(?: (?:found|available|at this time))?[.!]?$",
        html_to_text(html),
        re.IGNORECASE | re.MULTILINE,
    ):
        raise BoardError(f"Jobvite {board.board_id}: unrecognized or blocked job list")
    total = read_total_in_text(soup.get_text(" ", strip=True), *EVERY_TOTAL)
    return build_page(rows, partial(_parse_job, board=board), board, total=total)


def _parse_job(name: Tag, board: Board) -> ListedJob:
    link = name.select_one("a") or name.find_parent("a")
    url = read_job_link(link, ORIGIN)
    match = re.fullmatch(
        rf"/{re.escape(board.board_id)}/job/([A-Za-z0-9_-]+)/?", urlsplit(url).path
    )
    if match is None:
        raise ValueError(f"invalid Jobvite job link: {url}")
    row = name.find_parent(["tr", "li"]) or name.find_parent(class_="jv-job-item") or link
    return ListedJob(
        source_id=match[1],
        url=url,
        title=html_to_text(str(name)),
        location=select_text(row, ".jv-job-list-location"),
        department=select_text(row, ".jv-job-list-category"),
    )


fetcher = Fetcher()
