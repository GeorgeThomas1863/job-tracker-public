import json
import re
from dataclasses import dataclass
from functools import partial
from urllib.parse import quote, urlsplit

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    join_html,
    join_places,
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
    fetch_guarded,
    fetch_guarded_json,
    fetch_posting_page,
    require_match,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

DEFAULT_HOST = "www.paycomonline.net"
DOMAIN = ".paycomonline.net"
PAGE_SIZE = 40
CLIENT_KEY = re.compile(r"[0-9A-Fa-f]{32}")
SESSION_TOKEN = re.compile(r'"sessionJWT"\s*:\s*"([A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){2})"')
API_HOST = re.compile(r"\bportal-applicant-tracking\.(?:[a-z0-9-]+\.)*paycomonline\.net\b")


@dataclass(frozen=True)
class Session:
    api_url: str
    headers: dict[str, str]


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        session = await _open_session(http, board)
        if session is None:
            return BoardListing()
        return await walk_pages(partial(_load_page, http, board, session), board)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        session = await _open_session(http, board)
        if session is None:
            raise BoardError(f"Paycom {board.board_id}: board lists no jobs, cannot check {url}")
        detail_url = f"{session.api_url}/job-postings/{quote(source_id, safe='')}"
        fetch = partial(fetch_guarded_json, headers=session.headers, discard_cookies=True)
        data = await fetch_posting_page(fetch, http, detail_url)
        return _parse_posting(read_object(data, board).get("jobPosting"), url)


async def _open_session(http: HttpClient, board: Board) -> Session | None:
    """The signed token and API address the career page holds. None: the board has no jobs."""
    url = f"{_portal_url(board)}/career-page"
    # Boards share a host, so none may leave a cookie for another to send.
    response = await fetch_guarded(http, url, follow_same_host=True, discard_cookies=True)
    # Paycom sends a board without postings to its "jobs do not exist" page.
    if "/jobsnotexist" in urlsplit(response.url).path.lower():
        return None
    token = SESSION_TOKEN.search(response.text)
    api_host = API_HOST.search(response.text)
    if not token or not api_host:
        raise BoardError(f"Paycom career page holds no job session: {url}")
    headers = {"Authorization": f"Bearer {token[1]}", "Referer": url}
    return Session(f"https://{api_host[0]}/api/ats", headers)


def _portal_url(board: Board) -> str:
    key = require_match(CLIENT_KEY, board.board_id, "Paycom board ID")
    host = board.host or DEFAULT_HOST
    if not host.endswith(DOMAIN):
        raise BoardError(f"Invalid Paycom host: {host!r}")
    return f"{board_origin(host)}/v4/ats/web.php/portal/{key}"


async def _load_page(http: HttpClient, board: Board, session: Session, page: int) -> ListingPage:
    url = f"{session.api_url}/job-posting-previews/search"
    query = {"skip": page * PAGE_SIZE, "take": PAGE_SIZE, "filtersForQuery": {}}
    data = await fetch_guarded_json(
        http, url, method="POST", json=query, headers=session.headers, discard_cookies=True
    )
    rows = read_rows(data, "jobPostingPreviews", board)
    total = read_total(data, "jobPostingPreviewsCount", board)
    parse_job = partial(_parse_job, portal_url=_portal_url(board))
    return build_page(rows, parse_job, board, total=total)


def _parse_job(row: dict, portal_url: str) -> ListedJob:
    source_id = read_source_id(row.get("jobId"))
    return ListedJob(
        source_id=source_id,
        url=f"{portal_url}/jobs/{quote(source_id, safe='')}",
        title=html_to_text(row.get("jobTitle")),
        location=optional_text(row.get("locations")),
        is_remote=_parse_workplace(row.get("remoteType")),
        posted_at=parse_date(row.get("postedOn")),
    )


def _parse_workplace(value: str | None) -> bool | None:
    return parse_remote((value or "").removeprefix("Fully "))


def _parse_posting(detail: object, url: str) -> JobPosting:
    if not isinstance(detail, dict):
        raise BoardError(f"Missing Paycom posting: {url}")
    description = join_html([detail.get("description"), detail.get("qualifications")])
    require_description(description, "Paycom", url)
    places = [detail.get("location"), *(detail.get("secondaryLocations") or [])]
    return JobPosting(
        description,
        posted_at=parse_date(_read_search_data(detail, url).get("datePosted")),
        location=join_places(places),
        salary=optional_text(detail.get("salaryRange")),
    )


def _read_search_data(detail: dict, url: str) -> dict:
    """The schema.org copy of the posting, the only place that dates it."""
    try:
        data = json.loads(detail.get("googleJobJson") or "{}")
    except (ValueError, TypeError) as error:
        raise BoardError(f"Malformed Paycom posting data: {url}") from error
    return data if isinstance(data, dict) else {}


fetcher = Fetcher()
