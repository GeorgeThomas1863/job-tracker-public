import re
from functools import partial

from app.scrapers.base import Board, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    collect_country_codes,
    join_parts,
    parse_remote,
    read_source_id,
)
from app.scrapers.platforms.html_boards import read_html_posting, read_script_object
from app.scrapers.platforms.listings import build_listing
from app.scrapers.platforms.requesting import (
    board_origin,
    fetch_guarded_html,
    fetch_posting_page,
    require_match,
    require_on_host,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

DEFAULT_HOST = "recruiting.paylocity.com"
BOARD_GUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.IGNORECASE)
PAGE_DATA = r"window\.pageData\s*=\s*"
REMOVED_PATH = "/Recruiting/Jobs/JobNotFound"
# Some postings embed no job data: their text is each heading and the block under it.
SECTIONS = (
    ".job-preview-details .job-listing-header, .job-preview-details .job-listing-header + div"
)


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        origin = _board_origin(board)
        url = f"{origin}/Recruiting/Jobs/All/{_board_guid(board)}"
        data = read_script_object(await fetch_guarded_html(http, url), PAGE_DATA, url)
        return build_listing(data.get("Jobs"), partial(_parse_job, origin=origin), board)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        require_on_host(url, _board_origin(board))
        fetch = partial(fetch_guarded_html, follow_same_host=True, gone_path=REMOVED_PATH)
        return read_html_posting(await fetch_posting_page(fetch, http, url), url, SECTIONS)


def _board_origin(board: Board) -> str:
    return board_origin(board.host or DEFAULT_HOST)


def _board_guid(board: Board) -> str:
    return require_match(BOARD_GUID, board.board_id, "Paylocity board ID")


def _parse_job(row: dict, origin: str) -> ListedJob:
    source_id = read_source_id(row.get("JobId"))
    place = row.get("JobLocation") or {}
    return ListedJob(
        source_id=source_id,
        url=f"{origin}/Recruiting/Jobs/Details/{source_id}",
        title=html_to_text(row.get("JobTitle")),
        department=optional_text(row.get("HiringDepartment")),
        location=optional_text(row.get("LocationName"))
        or join_parts(place.get("City"), place.get("State")),
        country_codes=collect_country_codes(place.get("Country")),
        is_remote=parse_remote(row.get("IsRemote")),
        posted_at=parse_date(row.get("PublishedDate")),
    )


fetcher = Fetcher()
