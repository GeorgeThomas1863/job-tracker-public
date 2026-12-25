import re
from functools import partial

from app.scrapers.base import Board, BoardError, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    collect_country_codes,
    join_parts,
    join_places,
    read_source_id,
    salary_from_text,
)
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_rows,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import (
    PATH_SEGMENT,
    board_origin,
    fetch_guarded,
    fetch_guarded_json,
    read_cookies,
    read_json,
    require_match,
)
from app.scrapers.text import html_to_text, parse_date

PAGE_SIZE = 25
HOST = re.compile(r"[a-zA-Z0-9-]+\.dayforcehcm\.com")
CSRF_COOKIE = "__Host-next-auth.csrf-token="


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        tenant, portal = _split_board_id(board)
        headers = await _open_session(http, _origin(board))
        load_page = partial(_load_page, http, board, tenant, portal, headers)
        return await walk_pages(load_page, board, delay=0.3)


def _split_board_id(board: Board) -> tuple[str, str]:
    parts = board.board_id.split("/")
    if len(parts) != 2 or not all(PATH_SEGMENT.fullmatch(part) for part in parts):
        raise BoardError(f"Invalid Dayforce board ID: {board.board_id!r}")
    return parts[0], parts[1]


def _origin(board: Board) -> str:
    return board_origin(require_match(HOST, board.host, "Dayforce host"))


async def _open_session(http: HttpClient, origin: str) -> dict[str, str]:
    """The headers one board's searches need.

    Every board shares the client's cookie jar, and the token only works beside its own
    cookie. So each board keeps its cookie here and none of them enters the jar.
    """
    url = f"{origin}/api/auth/csrf"
    response = await fetch_guarded(http, url, discard_cookies=True)
    data = read_json(response, url)
    token = data.get("csrfToken") if isinstance(data, dict) else None
    for cookie in read_cookies(response):
        if token and cookie.startswith(CSRF_COOKIE):
            return {"x-csrf-token": token, "Cookie": cookie}
    raise BoardError(f"Dayforce gave no search token: {url}")


async def _load_page(
    http: HttpClient,
    board: Board,
    tenant: str,
    portal: str,
    headers: dict[str, str],
    page: int,
) -> ListingPage:
    origin = _origin(board)
    body = {
        "clientNamespace": tenant,
        "jobBoardCode": portal,
        "cultureCode": "en-US",
        "distanceUnit": 0,
        "paginationStart": page * PAGE_SIZE,
    }
    data = await fetch_guarded_json(
        http,
        f"{origin}/api/geo/{tenant}/jobposting/search",
        method="POST",
        json=body,
        headers=headers,
        discard_cookies=True,
    )
    rows = read_rows(data, "jobPostings", board)
    parse_job = partial(_parse_job, jobs_url=f"{origin}/en-US/{tenant}/{portal}/jobs")
    return build_page(rows, parse_job, board, total=read_total(data, "maxCount", board))


def _parse_job(row: dict, jobs_url: str) -> ListedJob:
    source_id = read_source_id(row.get("jobPostingId"))
    places = row.get("postingLocations") or []
    description = html_to_text(row.get("jobDescription"))
    return ListedJob(
        source_id=source_id,
        url=f"{jobs_url}/{source_id}",
        title=html_to_text(row.get("jobTitle")),
        location=join_places(_read_place(place) for place in places),
        country_codes=collect_country_codes(*(place.get("isoCountryCode") for place in places)),
        # False only says the job is not fully virtual, which may still mean hybrid.
        is_remote=True if row.get("hasVirtualLocation") else None,
        salary=salary_from_text(description),
        posted_at=parse_date(row.get("postingStartTimestampUTC")),
        description=description or None,
    )


def _read_place(place: dict) -> str | None:
    # The formatted address of a company site repeats the street and the site's name.
    if place.get("cityName"):
        return join_parts(place["cityName"], place.get("stateCode"), place.get("isoCountryCode"))
    return place.get("formattedAddress")


fetcher = Fetcher()
