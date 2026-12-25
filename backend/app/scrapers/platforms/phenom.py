import re
from functools import partial
from urllib.parse import quote

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import collect_country_codes, parse_remote, read_source_id
from app.scrapers.platforms.html_boards import read_script_object
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_object,
    read_rows,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.phenom_posting import (
    STATE_MARKER,
    read_phenom_location,
    read_phenom_posting,
)
from app.scrapers.platforms.requesting import (
    board_origin,
    fetch_guarded_html,
    fetch_posting_page,
    require_match,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

PAGE_SIZE = 10
LOCALE = re.compile(r"[a-zA-Z]{2,10}/[a-zA-Z]{2}(?:[-_][a-zA-Z]{2})?")


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        return await walk_pages(partial(_load_page, http, board), board, delay=0.3)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        base = _board_url(board)
        if not url.startswith(f"{base}/job/"):
            raise BoardError(f"Invalid Phenom posting URL: {url}")
        html = await fetch_posting_page(fetch_guarded_html, http, url)
        return read_phenom_posting(html, url)


def _board_url(board: Board) -> str:
    locale = require_match(LOCALE, board.board_id, "Phenom locale")
    return f"{board_origin(board.host)}/{locale}"


async def _load_page(http: HttpClient, board: Board, page: int) -> ListingPage:
    base = _board_url(board)
    url = f"{base}/search-results?from={page * PAGE_SIZE}&s=1"
    state = read_script_object(await fetch_guarded_html(http, url), STATE_MARKER, url)
    search = read_object(state.get("eagerLoadRefineSearch"), board)
    rows = read_rows(search.get("data"), "jobs", board)
    total = read_total(search, "totalHits", board)
    return build_page(rows, partial(_parse_job, base=base), board, total=total)


def _parse_job(row: dict, base: str) -> ListedJob:
    source_id = read_source_id(row.get("jobId"))
    sequence = read_source_id(row.get("jobSeqNo"))
    title = html_to_text(row.get("title"))
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "job"
    return ListedJob(
        source_id=source_id,
        url=f"{base}/job/{quote(sequence, safe='')}/{slug}",
        title=title,
        department=optional_text(row.get("department") or row.get("category")),
        location=read_phenom_location(row),
        country_codes=_countries(row),
        is_remote=parse_remote(row.get("workLocationOption") or row.get("remote")),
        posted_at=parse_date(row.get("postedDate")),
    )


def _countries(row: dict) -> list[str]:
    countries = [row.get("country") or row.get("ml_country")]
    for place in row.get("multi_location") or []:
        if isinstance(place, dict):
            countries.append(place.get("country"))
    return collect_country_codes(*countries)


fetcher = Fetcher()
