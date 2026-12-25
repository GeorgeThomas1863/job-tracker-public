import re
from functools import partial
from urllib.parse import urlsplit

from bs4 import BeautifulSoup, Tag

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.embedded_job import find_embedded_job, read_embedded_posting
from app.scrapers.platforms.html_boards import (
    OF_TOTAL,
    find_job_rows,
    raise_if_removed,
    read_job_link,
    read_total_in_text,
    says_no_jobs,
    select_date,
    select_text,
)
from app.scrapers.platforms.listings import ListingPage, build_page, walk_pages
from app.scrapers.platforms.requesting import (
    PATH_SEGMENT,
    board_origin,
    fetch_guarded_html,
    fetch_posting_page,
    require_match,
    require_on_host,
)
from app.scrapers.text import html_to_text

HOST = re.compile(r"[a-zA-Z0-9-]+\.icims\.com")
JOB_PATH = re.compile(r"^/jobs/(\d+)/[^/]+/job/?$", re.IGNORECASE)


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        return await walk_pages(partial(_load_page, http, board), board, delay=0.4)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        require_on_host(url, _origin(board))
        detail_url = urlsplit(url)._replace(query="in_iframe=1", fragment="").geturl()
        html = await fetch_posting_page(_fetch_page, http, detail_url)
        if find_embedded_job(html) is None:
            raise_if_removed(html_to_text(html), url)
        return read_embedded_posting(html, url)


def _origin(board: Board) -> str:
    require_match(PATH_SEGMENT, board.board_id, "iCIMS board ID")
    return board_origin(require_match(HOST, board.host, "iCIMS host"))


async def _load_page(http: HttpClient, board: Board, page: int) -> ListingPage:
    origin = _origin(board)
    url = f"{origin}/jobs/search?ss=1&in_iframe=1&pr={page}"
    soup = BeautifulSoup(await _fetch_page(http, url), "html.parser")
    rows = find_job_rows(soup, _job_key, ".iCIMS_JobListingRow")
    if not rows and not says_no_jobs(soup.get_text()):
        raise BoardError(f"Unrecognized iCIMS search page: {url}")
    total = read_total_in_text(soup.get_text(" "), OF_TOTAL)
    return build_page(rows, partial(_parse_job, origin=origin), board, total=total)


async def _fetch_page(http: HttpClient, url: str) -> str:
    # These sites challenge a client that imitates a browser and let a plain one through.
    return await fetch_guarded_html(
        http,
        url,
        follow_same_host=True,
        impersonate=None,
        headers={"User-Agent": "Mozilla/5.0"},
    )


def _job_key(href: str) -> str | None:
    match = JOB_PATH.fullmatch(urlsplit(href).path)
    return match[1] if match else None


def _parse_job(link: Tag, origin: str) -> ListedJob:
    url = read_job_link(link, origin)
    row = link.find_parent(class_="iCIMS_JobListingRow") or link.parent
    return ListedJob(
        source_id=_job_key(url),
        url=urlsplit(url)._replace(query="", fragment="").geturl(),
        title=html_to_text(str(link)),
        location=select_text(row, ".iCIMS_JobHeaderField_JobLocation, .iCIMS_JobLocation"),
        posted_at=select_date(row, "time, .iCIMS_JobHeaderField_PostedDate"),
    )


fetcher = Fetcher()
