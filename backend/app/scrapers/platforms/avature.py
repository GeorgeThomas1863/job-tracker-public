import re
from dataclasses import dataclass
from functools import partial
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup, Tag

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.avature_portal import (
    PAGE_SIZE,
    Portal,
    find_portal_settings,
)
from app.scrapers.platforms.avature_posting import (
    fetch_page,
    parse_avature_date,
    parse_posting,
    read_fields,
    read_pay,
)
from app.scrapers.platforms.fields import parse_country_codes, parse_remote, read_source_id
from app.scrapers.platforms.html_boards import (
    OF_TOTAL,
    find_job_rows,
    read_job_link,
    read_total_in_text,
    says_no_jobs,
    select_date_text,
    select_text,
)
from app.scrapers.platforms.listings import ListingPage, build_page, walk_pages
from app.scrapers.platforms.requesting import (
    error_status,
    fetch_posting_page,
    require_on_host,
)
from app.scrapers.text import html_to_text, is_safe_url

DETAIL_PATH = re.compile(r"/(?:JobDetail|FolderDetail)/(?:[^/]+/)?(\d+)/?$", re.IGNORECASE)


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        base = _board_url(board)
        first, marketplace = await _first_page(http, base)
        portal = find_portal_settings(first)
        if portal:
            search = Portal(http, board, base, portal)
        else:
            search = Search(http, board, base, first, marketplace)
        return await walk_pages(search.load_page, board, delay=0.5)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        require_on_host(url, _board_url(board))
        html = await fetch_posting_page(fetch_page, http, url)
        return parse_posting(html, url)


@dataclass
class Search:
    """One walk through result pages, which are asked for by the number of jobs already sent."""

    http: HttpClient
    board: Board
    base: str
    first: str
    marketplace: bool
    offset: int = 0

    async def load_page(self, number: int) -> ListingPage:
        html = self.first
        if number:
            folder = _uses_folder_paging(self.first)
            url = _listing_url(self.base, self.offset, self.marketplace, folder)
            html = await fetch_page(self.http, url)
        rows = _listing_rows(html)
        soup = BeautifulSoup(html, "html.parser")
        if not rows and not says_no_jobs(soup.get_text()):
            raise BoardError(f"Unrecognized Avature search page: {self.base}")
        self.offset += len(rows)
        total = read_total_in_text(soup.get_text(" "), OF_TOTAL)
        return build_page(rows, partial(_parse_job, base=self.base), self.board, total=total)


def _board_url(board: Board) -> str:
    url = board.board_id
    if not is_safe_url(url):
        raise BoardError(f"Invalid Avature careers URL: {url!r}")
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.username
        or parts.password
        or parts.query
        or parts.fragment
        or not re.fullmatch(r"[a-zA-Z0-9.-]+", parts.netloc)
        or not re.fullmatch(r"(?:/[a-zA-Z0-9_-]+)+/?", parts.path)
    ):
        raise BoardError(f"Invalid Avature careers URL: {url!r}")
    if board.host and board.host != parts.hostname:
        raise BoardError(f"Avature board host does not match URL: {board.host!r}")
    return url.rstrip("/")


async def _first_page(http: HttpClient, base: str) -> tuple[str, bool]:
    """The first result page, and whether the board is a marketplace with its own address."""
    try:
        html = await fetch_page(http, _listing_url(base, 0, False, False))
    except BoardError as error:
        if error_status(error) != 404:
            raise
    else:
        if _listing_rows(html) or find_portal_settings(html):
            return html, False
    return await fetch_page(http, _listing_url(base, 0, True, False)), True


def _listing_url(base: str, offset: int, marketplace: bool, folder: bool) -> str:
    prefix = "folder" if folder else "job"
    path = base if marketplace else f"{base}/SearchJobs/"
    return f"{path}?{prefix}RecordsPerPage={PAGE_SIZE}&{prefix}Offset={offset}"


def _uses_folder_paging(html: str) -> bool:
    for link in _listing_rows(html):
        if "/folderdetail/" in urlsplit(str(link.get("href", ""))).path.lower():
            return True
    return False


def _listing_rows(html: str) -> list[Tag]:
    soup = BeautifulSoup(html, "html.parser")
    return find_job_rows(soup, _job_key, "article.article--result")


def _job_key(href: str) -> str | None:
    parts = urlsplit(href)
    match = DETAIL_PATH.search(parts.path)
    if match:
        return match[1]
    if "JobDetail" in parts.path:
        return parse_qs(parts.query).get("jobId", [None])[0]
    return None


def _parse_job(link: Tag, base: str) -> ListedJob:
    url = read_job_link(link, base + "/")
    parts = urlsplit(url)
    query = "" if DETAIL_PATH.search(parts.path) else parts.query
    row = link.find_parent("article") or link.parent
    fields = read_fields(row)
    return ListedJob(
        source_id=read_source_id(_job_key(url)),
        url=parts._replace(query=query, fragment="").geturl(),
        title=html_to_text(str(link)),
        location=select_text(row, ".field--locations, .list-item-location"),
        posted_at=parse_avature_date(select_date_text(row, "time, .list-item-posted")),
        country_codes=parse_country_codes(fields.get("country")),
        is_remote=parse_remote(fields.get("work model") or fields.get("workplace type")),
        salary=read_pay(fields),
    )


fetcher = Fetcher()
