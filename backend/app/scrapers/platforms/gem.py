from app.scrapers.base import Board, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    join_places,
    parse_remote,
    read_source_id,
    salary_from_text,
)
from app.scrapers.platforms.listings import build_listing
from app.scrapers.platforms.requesting import (
    PATH_SEGMENT,
    fetch_guarded_json,
    require_match,
)
from app.scrapers.text import html_to_text, optional_text, parse_date


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        rows = await fetch_guarded_json(http, _listing_url(board))
        return build_listing(rows, _parse_job, board)


def _listing_url(board: Board) -> str:
    board_id = require_match(PATH_SEGMENT, board.board_id, "Gem board ID")
    return f"https://api.gem.com/job_board/v0/{board_id}/job_posts/"


def _parse_job(job: dict) -> ListedJob:
    description = html_to_text(job.get("content"))
    departments = job.get("departments") or [{}]
    return ListedJob(
        source_id=read_source_id(job.get("id")),
        url=job.get("absolute_url"),
        title=html_to_text(job.get("title")),
        department=optional_text(departments[0].get("name")),
        location=_read_location(job),
        is_remote=parse_remote(job.get("location_type")),
        salary=salary_from_text(description),
        posted_at=parse_date(job.get("first_published_at")),
        description=description or None,
    )


def _read_location(job: dict) -> str | None:
    named = (job.get("location") or {}).get("name")
    if named:
        return optional_text(named)
    offices = job.get("offices") or []
    return join_places((office.get("location") or {}).get("name") for office in offices)


fetcher = Fetcher()
