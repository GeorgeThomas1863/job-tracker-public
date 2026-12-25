from functools import partial

from app.scrapers.base import Board, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    collect_country_codes,
    join_places,
    parse_remote,
    read_source_id,
)
from app.scrapers.platforms.html_boards import read_html_posting
from app.scrapers.platforms.listings import build_listing
from app.scrapers.platforms.requesting import (
    fetch_guarded_html,
    fetch_guarded_json,
    fetch_posting_page,
    read_board_link,
    require_on_host,
    subdomain_origin,
)
from app.scrapers.text import html_to_text, optional_text, parse_date


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        origin = _board_origin(board)
        rows = await fetch_guarded_json(http, f"{origin}/json", follow_same_host=True)
        return build_listing(rows, partial(_parse_job, origin=origin), board)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        require_on_host(url, _board_origin(board))
        fetch = partial(fetch_guarded_html, follow_same_host=True)
        html = await fetch_posting_page(fetch, http, url)
        return read_html_posting(html, url, "div.description")


def _board_origin(board: Board) -> str:
    return subdomain_origin(board.board_id, "breezy.hr", "Breezy")


def _parse_job(position: dict, origin: str) -> ListedJob:
    places = position.get("locations") or [position.get("location") or {}]
    countries = [(place.get("country") or {}).get("id") for place in places]
    return ListedJob(
        source_id=read_source_id(position.get("id")),
        url=read_board_link(position["url"], origin),
        title=html_to_text(position.get("name")),
        department=optional_text(position.get("department")),
        location=join_places(place.get("name") for place in places),
        country_codes=collect_country_codes(*countries),
        is_remote=_read_remote(places),
        salary=optional_text(position.get("salary")),
        posted_at=parse_date(position.get("published_date")),
    )


def _read_remote(places: list[dict]) -> bool | None:
    """Remote when any of the places is."""
    answers = [_read_place_remote(place) for place in places]
    if True in answers:
        return True
    return False if False in answers else None


def _read_place_remote(place: dict) -> bool | None:
    # Breezy sets is_remote on hybrid places too.
    if (place.get("remote_details") or {}).get("value") == "hybrid":
        return False
    return parse_remote(place.get("is_remote"))


fetcher = Fetcher()
