import re
from functools import partial

from app.scrapers.base import Board, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    join_parts,
    parse_country_codes,
    parse_remote,
    read_source_id,
    require_description,
)
from app.scrapers.platforms.listings import build_listing, read_object, read_rows, read_total
from app.scrapers.platforms.requesting import (
    fetch_guarded_json,
    fetch_posting_page,
    require_match,
    subdomain_origin,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

JOB_ID = re.compile(r"\d+")


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        origin = _origin(board)
        data = read_object(await fetch_guarded_json(http, f"{origin}/careers/list"), board)
        rows = read_rows(data, "result", board)
        total = read_total(read_object(data.get("meta", {}), board), "totalCount", board)
        return build_listing(rows, partial(_parse_job, origin=origin), board, total)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        detail_url = f"{_origin(board)}/careers/{_job_id(source_id)}/detail"
        data = await fetch_posting_page(fetch_guarded_json, http, detail_url)
        return _parse_posting(data, board, source_id)


def _origin(board: Board) -> str:
    return subdomain_origin(board.board_id, "bamboohr.com", "BambooHR")


def _job_id(value: str | int) -> str:
    return require_match(JOB_ID, read_source_id(value), "BambooHR job ID")


def _parse_job(row: dict, origin: str) -> ListedJob:
    source_id = read_source_id(row.get("id"))
    if not source_id.isdecimal():
        raise ValueError(f"invalid BambooHR job ID: {source_id}")
    location = row.get("location") or {}
    ats_location = row.get("atsLocation") or {}
    return ListedJob(
        source_id=source_id,
        url=f"{origin}/careers/{source_id}",
        title=html_to_text(row.get("jobOpeningName")),
        department=optional_text(row.get("departmentLabel")),
        location=_location(row),
        country_codes=parse_country_codes(
            location.get("addressCountry") or ats_location.get("country")
        ),
        is_remote=parse_remote(row.get("isRemote")),
        salary=optional_text(row.get("compensation")),
    )


def _parse_posting(data: object, board: Board, source_id: str) -> JobPosting:
    result = read_object(read_object(data, board).get("result"), board)
    opening = read_object(result.get("jobOpening"), board)
    description = html_to_text(opening.get("description"))
    require_description(description, "BambooHR", source_id)
    return JobPosting(
        description,
        posted_at=parse_date(opening.get("datePosted")),
        location=_location(opening),
        salary=optional_text(opening.get("compensation")),
    )


def _location(row: dict) -> str | None:
    location = row.get("location") or {}
    named = join_parts(location.get("city"), location.get("state"), location.get("addressCountry"))
    if named:
        return named
    location = row.get("atsLocation") or {}
    # A city-state gives the same name twice.
    return join_parts(*dict.fromkeys([location.get("city"), location.get("country")]))


fetcher = Fetcher()
