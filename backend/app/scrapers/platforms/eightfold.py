import asyncio
import logging
import re
from dataclasses import dataclass
from functools import partial
from urllib.parse import quote, urlencode

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    join_places,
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
    board_origin,
    error_status,
    fetch_guarded,
    fetch_posting_page,
    read_board_link,
    read_json,
    require_match,
    require_on_host,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

PAGE_SIZE = 10
REQUEST_DELAY = 0.8
THROTTLE_DELAY = 15
DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", re.IGNORECASE)
request_gate = asyncio.Lock()
logger = logging.getLogger(__name__)


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        api = BoardApi(http, board, _board_origin(board))
        return await walk_pages(api.load_page, board)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        origin = _board_origin(board)
        require_on_host(url, origin)
        try:
            source_id = read_source_id(source_id)
        except ValueError as error:
            raise BoardError(f"Invalid Eightfold posting: {url}") from error
        fetch = partial(_fetch_detail, board=board, source_id=source_id)
        data = await fetch_posting_page(fetch, http, origin)
        return _parse_posting(data, source_id)


@dataclass
class BoardApi:
    """One company's job API: the pcsx one, or the older apply/v2 one where pcsx is off."""

    http: HttpClient
    board: Board
    origin: str
    uses_pcsx: bool = True

    async def load_page(self, number: int) -> ListingPage:
        params = {
            "domain": self.board.board_id,
            "query": "",
            "location": "",
            "start": number * PAGE_SIZE,
        }
        data = await self.fetch("search", "jobs", params)
        rows = read_rows(data, "positions", self.board)
        total = read_total(data, "count", self.board)
        parse_job = partial(_parse_job, origin=self.origin)
        return build_page(rows, parse_job, self.board, total=total)

    async def fetch(self, pcsx_path: str, apply_path: str, params: dict) -> dict:
        if self.uses_pcsx:
            url = f"{self.origin}/api/pcsx/{pcsx_path}?{urlencode(params)}"
            try:
                data = await _fetch_api(self.http, self.board, url)
                return read_object(data.get("data"), self.board)
            except BoardError as error:
                if not _is_pcsx_disabled(error):
                    raise
                self.uses_pcsx = False
        url = f"{self.origin}/api/apply/v2/{apply_path}?{urlencode(params)}"
        return await _fetch_api(self.http, self.board, url)


def _board_origin(board: Board) -> str:
    require_match(DOMAIN, board.board_id, "Eightfold domain")
    return board_origin(require_match(DOMAIN, board.host, "Eightfold host"))


async def _fetch_detail(http: HttpClient, origin: str, *, board: Board, source_id: str) -> dict:
    params = {"domain": board.board_id, "position_id": source_id, "hl": "en"}
    api = BoardApi(http, board, origin)
    return await api.fetch("position_details", f"jobs/{quote(source_id, safe='')}", params)


async def _fetch_api(http: HttpClient, board: Board, url: str) -> dict:
    async with request_gate:
        await asyncio.sleep(REQUEST_DELAY)
        for attempt in range(2):
            response = await fetch_guarded(http, url)
            if "please try again later" not in response.text.lower():
                return read_object(read_json(response, url), board)
            if attempt == 0:
                logger.warning(
                    "Eightfold throttled %s; retrying in %s seconds", url, THROTTLE_DELAY
                )
                await asyncio.sleep(THROTTLE_DELAY)
        raise BoardError(f"Eightfold rate limited after retry: {url}: Please try again later")


def _is_pcsx_disabled(error: BoardError) -> bool:
    if error_status(error) != 403:
        return False
    try:
        message = error.__cause__.response.json().get("message")
    except (ValueError, AttributeError):
        return False
    return message == "PCSX is not enabled for this user."


def _parse_job(row: dict, origin: str) -> ListedJob:
    source_id = read_source_id(row.get("id"))
    path = row.get("positionUrl") or row.get("canonicalPositionUrl")
    url = read_board_link(path or f"/careers/job/{quote(source_id, safe='')}", origin)
    return ListedJob(
        source_id=source_id,
        url=url,
        title=html_to_text(row.get("name")),
        department=optional_text(row.get("department")),
        location=_read_location(row),
        country_codes=parse_country_codes(row.get("country")),
        is_remote=parse_remote(row.get("workLocationOption") or row.get("work_location_option")),
        salary=optional_text(row.get("salary")),
        posted_at=parse_date(row.get("postedTs") or row.get("t_create")),
    )


def _read_location(row: dict) -> str | None:
    locations = row.get("locations") or row.get("location")
    if isinstance(locations, list):
        return join_places(locations)
    return optional_text(locations)


def _parse_posting(data: dict, source_id: str) -> JobPosting:
    description = html_to_text(data.get("jobDescription") or data.get("job_description"))
    require_description(description, "Eightfold", source_id)
    return JobPosting(
        description,
        posted_at=parse_date(data.get("postedTs") or data.get("t_create")),
        location=_read_location(data),
    )


fetcher = Fetcher()
