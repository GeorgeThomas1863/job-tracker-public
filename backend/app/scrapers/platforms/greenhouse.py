import logging
from html import unescape

from app.scrapers.base import Board, BoardError, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    format_salary_range,
    parse_remote,
    read_source_id,
    salary_from_text,
)
from app.scrapers.platforms.listings import build_listing, read_rows, read_total
from app.scrapers.platforms.requesting import fetch_json
from app.scrapers.text import html_to_text, optional_text, parse_date

HOSTS = ("api.greenhouse.io", "boards-api.greenhouse.io", "boards.eu.greenhouse.io")
SALARY_FIELD_WORDS = ("pay", "salary", "compensation")
logger = logging.getLogger(__name__)


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        data = await fetch_board(board, http)
        rows = read_rows(data, "jobs", board)
        total = read_total(data.get("meta") or {}, "total", board)
        return build_listing(rows, parse_job, board, total)


async def fetch_board(board: Board, http: HttpClient) -> dict:
    telling_error = None
    for host in HOSTS:
        url = f"https://{host}/v1/boards/{board.board_id}/jobs?content=true&pay_transparency=true"
        try:
            return await fetch_json(http, url)
        except BoardError as error:
            logger.warning("Greenhouse %s at %s: %s", board.board_id, host, error)
            if telling_error is None or rank_error(error) > rank_error(telling_error):
                telling_error = error
    raise BoardError(f"Greenhouse {board.board_id}: {telling_error}") from telling_error


def rank_error(error: Exception) -> int:
    # A block says the most. A 404 says the least: the EU host answers it for every US board.
    status = getattr(getattr(error.__cause__, "response", None), "status_code", None)
    if status in {403, 429}:
        return 2
    return 0 if status == 404 else 1


def parse_job(job: dict) -> ListedJob:
    departments = job.get("departments") or [{}]
    location = optional_text((job.get("location") or {}).get("name"))
    metadata = job.get("metadata") or []
    # Greenhouse sends the description HTML with its tags escaped.
    description = html_to_text(unescape(job.get("content") or ""))
    return ListedJob(
        source_id=read_source_id(job.get("id")),
        url=job.get("absolute_url"),
        title=html_to_text(job.get("title")),
        department=optional_text(departments[0].get("name")),
        location=location,
        is_remote=read_remote(metadata),
        salary=format_pay_ranges(job.get("pay_input_ranges"))
        or read_metadata_salary(metadata)
        or salary_from_text(description),
        posted_at=parse_date(job.get("first_published")),
        description=description,
    )


def read_remote(metadata: list) -> bool | None:
    for entry in metadata:
        if entry.get("name") == "Location Type":
            workplace = parse_remote(entry.get("value"))
            if workplace is not None:
                return workplace
    return None


def format_pay_ranges(ranges: list | None) -> str | None:
    lines = []
    for pay in ranges or []:
        low, high = pay.get("min_cents"), pay.get("max_cents")
        if low is None or high is None:
            continue
        amount = format_salary_range(low / 100, high / 100, pay.get("currency_type"))
        if amount:
            lines.append(f"{(pay.get('title') or 'Salary').rstrip(':')}: {amount}")
    return "\n".join(lines) or None


def read_metadata_salary(metadata: list) -> str | None:
    for entry in metadata:
        name = (entry.get("name") or "").lower()
        if not any(word in name for word in SALARY_FIELD_WORDS):
            continue
        value = entry.get("value")
        if isinstance(value, str) and "$" in value:
            return html_to_text(value)
        if isinstance(value, dict):
            amount = format_salary_range(
                value.get("min_value"), value.get("max_value"), value.get("currency_type")
            )
            if amount:
                return amount
    return None


fetcher = Fetcher()
