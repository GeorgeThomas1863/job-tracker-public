import asyncio
import re
from dataclasses import dataclass, field
from functools import partial
from urllib.parse import urlsplit

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    join_html,
    join_parts,
    parse_country_codes,
    parse_remote,
    read_source_id,
    require_description,
)
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_object,
    read_rows,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import (
    PATH_SEGMENT,
    fetch_json,
    fetch_posting_page,
    post_json,
    require_match,
    require_on_host,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

REQUEST_DELAY = 1
ORIGIN = "https://apply.workable.com"


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        search = Search(http, board, _api_url(board, "v3"))
        return await walk_pages(search.load_page, board, delay=REQUEST_DELAY)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        api_url = _api_url(board, "v2")
        shortcode = _posting_shortcode(url, board)
        await asyncio.sleep(REQUEST_DELAY)
        data = read_object(
            await fetch_posting_page(fetch_json, http, f"{api_url}/{shortcode}"), board
        )
        return _parse_posting(data, source_id)


@dataclass
class Search:
    """One walk through a board, where each answer carries the token for the next page."""

    http: HttpClient
    board: Board
    api_url: str
    token: str | None = None
    used_tokens: set[str] = field(default_factory=set)

    async def load_page(self, number: int) -> ListingPage:
        data = read_object(await _fetch_page(self.http, self.api_url, self.token), self.board)
        rows = read_rows(data, "results", self.board)
        total = read_total(data, "total", self.board)
        self.token = self.read_next_token(data)
        return build_page(
            rows,
            partial(_parse_job, board=self.board),
            self.board,
            total=total,
            has_next=self.token is not None,
        )

    def read_next_token(self, data: dict) -> str | None:
        token = data.get("nextPage")
        if token is None or token == "":
            return None
        if not isinstance(token, str) or token in self.used_tokens:
            raise BoardError(f"Workable {self.board.board_id}: invalid or repeated page token")
        self.used_tokens.add(token)
        return token


def _api_url(board: Board, version: str) -> str:
    account = require_match(PATH_SEGMENT, board.board_id, "Workable account")
    return f"{ORIGIN}/api/{version}/accounts/{account}/jobs"


async def _fetch_page(http: HttpClient, url: str, token: str | None) -> dict:
    return await post_json(
        http,
        url,
        {
            "query": "",
            "token": token,
            "department": [],
            "location": [],
            "workplace": [],
            "worktype": [],
        },
    )


def _parse_job(row: dict, board: Board) -> ListedJob:
    shortcode = row.get("shortcode")
    if not isinstance(shortcode, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", shortcode):
        raise ValueError("missing or invalid posting shortcode")
    departments = row.get("department") or []
    location = row.get("location") or {}
    return ListedJob(
        source_id=read_source_id(row.get("id")),
        url=f"{ORIGIN}/{board.board_id}/j/{shortcode}/",
        title=html_to_text(row.get("title")),
        department=optional_text(departments[0]) if departments else None,
        location=_location_text(location),
        country_codes=parse_country_codes(location.get("country_code") or location.get("country")),
        is_remote=parse_remote(row.get("workplace")),
        posted_at=parse_date(row.get("published")),
    )


def _posting_shortcode(url: str, board: Board) -> str:
    require_on_host(url, ORIGIN)
    match = re.fullmatch(rf"/{re.escape(board.board_id)}/j/([A-Za-z0-9_-]+)/?", urlsplit(url).path)
    if not match:
        raise BoardError(f"Invalid Workable posting URL: {url!r}")
    return match[1]


def _parse_posting(data: dict, source_id: str) -> JobPosting:
    description = join_html(
        [data.get("description"), data.get("requirements"), data.get("benefits")]
    )
    require_description(description, "Workable", source_id)
    return JobPosting(
        description,
        posted_at=parse_date(data.get("published")),
        location=_location_text(data.get("location") or {}),
    )


def _location_text(location: dict) -> str | None:
    return join_parts(location.get("city"), location.get("region"), location.get("country"))


fetcher = Fetcher()
