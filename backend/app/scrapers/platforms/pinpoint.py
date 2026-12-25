from functools import partial

from app.scrapers.base import Board, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.embedded_job import read_embedded_posting
from app.scrapers.platforms.fields import (
    format_salary_range,
    join_html,
    join_parts,
    parse_remote,
    read_source_id,
    salary_from_text,
    with_period,
)
from app.scrapers.platforms.listings import build_listing, read_rows
from app.scrapers.platforms.requesting import (
    board_origin,
    fetch_guarded_html,
    fetch_guarded_json,
    fetch_posting_page,
    read_board_link,
    require_on_host,
    subdomain_origin,
)
from app.scrapers.text import html_to_text, optional_text

DESCRIPTION_FIELDS = ("description", "key_responsibilities", "skills_knowledge_expertise")


class Fetcher:
    # The listing has the text but no posting date. Only the job page has both.
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        origin = _board_origin(board)
        data = await fetch_guarded_json(http, f"{origin}/postings.json", follow_same_host=True)
        rows = read_rows(data, "data", board)
        return build_listing(rows, partial(_parse_job, origin=origin), board)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        require_on_host(url, _board_origin(board))
        fetch = partial(fetch_guarded_html, follow_same_host=True)
        html = await fetch_posting_page(fetch, http, url)
        return read_embedded_posting(html, url)


def _board_origin(board: Board) -> str:
    if board.host:
        return board_origin(board.host)
    return subdomain_origin(board.board_id, "pinpointhq.com", "Pinpoint")


def _parse_job(posting: dict, origin: str) -> ListedJob:
    job = posting.get("job") or {}
    return ListedJob(
        source_id=read_source_id(posting.get("id")),
        url=read_board_link(posting["path"], origin),
        title=html_to_text(posting.get("title")),
        department=optional_text((job.get("department") or {}).get("name")),
        location=_read_location(posting.get("location") or {}),
        is_remote=parse_remote(posting.get("workplace_type")),
        salary=_read_salary(posting),
    )


def _read_location(place: dict) -> str | None:
    # A remote job's city is just "Remote"; the site's name for it says where.
    city = place.get("city")
    named = None if city == "Remote" else join_parts(city, place.get("province"))
    return named or optional_text(place.get("name"))


def _read_salary(posting: dict) -> str | None:
    written = optional_text(posting.get("compensation"))
    if written:
        return written
    pay = format_salary_range(
        posting.get("compensation_minimum"),
        posting.get("compensation_maximum"),
        posting.get("compensation_currency"),
    )
    if pay:
        return with_period(pay, posting.get("compensation_frequency"))
    return salary_from_text(join_html([posting.get(field) for field in DESCRIPTION_FIELDS]))


fetcher = Fetcher()
