import re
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
)
from app.scrapers.platforms.listings import build_listing
from app.scrapers.platforms.requesting import (
    fetch_guarded_html,
    fetch_posting_page,
    require_on_host,
    subdomain_origin,
)
from app.scrapers.text import html_to_text, optional_text


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        origin = _board_origin(board)
        html = await fetch_guarded_html(http, f"{origin}/apply", follow_same_host=True)
        soup = BeautifulSoup(html, "html.parser")
        rows = _read_rows(soup, board)
        total = read_total_in_text(soup.get_text(" ", strip=True), *EVERY_TOTAL)
        return build_listing(rows, partial(_parse_job, origin=origin), board, total)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        require_on_host(url, _board_origin(board))
        fetch = partial(fetch_guarded_html, follow_same_host=True)
        html = await fetch_posting_page(fetch, http, url)
        return read_html_posting(html, url, "#job-description")


def _board_origin(board: Board) -> str:
    return subdomain_origin(board.board_id, "applytojob.com", "JazzHR")


def _read_rows(soup: BeautifulSoup, board: Board) -> list[Tag]:
    rows = soup.select("li.list-group-item")
    if not rows and not re.search(
        r"no (?:openings|open positions|jobs)|current openings", soup.get_text(" "), re.IGNORECASE
    ):
        raise BoardError(f"JazzHR {board.board_id}: unrecognized or blocked job list")
    return rows


def _parse_job(row: Tag, origin: str) -> ListedJob:
    link = row.select_one("h3 a, .list-group-item-heading a")
    url = read_job_link(link, origin)
    match = re.fullmatch(r"/apply/([A-Za-z0-9]+)/[^/]+/?", urlsplit(url).path)
    if match is None:
        raise ValueError(f"invalid JazzHR job link: {url}")
    return ListedJob(
        source_id=match[1],
        url=url,
        title=html_to_text(str(link)),
        location=_read_icon_field(row, ".fa-map-marker"),
        department=_read_icon_field(row, ".fa-sitemap"),
    )


def _read_icon_field(row: Tag, selector: str) -> str | None:
    icon = row.select_one(selector)
    return optional_text(str(icon.parent)) if icon is not None else None


fetcher = Fetcher()
