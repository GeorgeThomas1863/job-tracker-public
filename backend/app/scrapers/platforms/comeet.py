import json
import re

from app.scrapers.base import Board, BoardError, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    join_html,
    parse_country_codes,
    parse_remote,
    read_source_id,
    salary_from_text,
)
from app.scrapers.platforms.listings import build_listing
from app.scrapers.platforms.requesting import fetch_json, fetch_text
from app.scrapers.text import html_to_text, optional_text, parse_date


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        slug, uid = split_board_id(board)
        token = await fetch_token(slug, uid, http)
        rows = await fetch_json(
            http,
            f"https://www.comeet.co/careers-api/2.0/company/{uid}/positions",
            params={"token": token, "details": "true"},
        )
        return build_listing(rows, parse_job, board)


def split_board_id(board: Board) -> tuple[str, str]:
    slug, _, uid = board.board_id.partition("/")
    if not slug or not uid:
        raise BoardError(f"Comeet {board.board_id}: board ID must be slug/uid")
    return slug, uid


async def fetch_token(slug: str, uid: str, http: HttpClient) -> str:
    try:
        return read_token(await fetch_text(http, f"https://www.comeet.com/jobs/{slug}/{uid}"))
    except ValueError as error:
        raise BoardError(f"Comeet {slug}/{uid}: token fetch failed: {error}") from error


def read_token(page: str) -> str:
    match = re.search(r"\bCOMPANY_DATA\s*=\s*", page)
    if match is None:
        raise ValueError("company page has no COMPANY_DATA")
    company, _ = json.JSONDecoder().raw_decode(page, match.end())
    token = company.get("token") if isinstance(company, dict) else None
    if not token:
        raise ValueError("COMPANY_DATA has no token")
    return token


def parse_job(job: dict) -> ListedJob:
    location = job.get("location") or {}
    description = build_description(job.get("details") or [])
    return ListedJob(
        source_id=read_source_id(job.get("uid")),
        url=job.get("url_active_page") or job.get("url_comeet_hosted_page"),
        title=html_to_text(job.get("name")),
        department=optional_text(job.get("department")),
        location=optional_text(location.get("name")),
        country_codes=parse_country_codes(location.get("country")),
        is_remote=read_remote(job.get("workplace_type"), location),
        salary=salary_from_text(description),
        posted_at=parse_date(job.get("time_updated")),
        description=description,
    )


def build_description(details: list) -> str:
    values = []
    for detail in sorted(details, key=read_detail_order):
        values.append(detail.get("value"))
    return join_html(values)


def read_detail_order(detail: dict) -> int:
    return detail.get("order") or 0


def read_remote(workplace_type: str | None, location: dict) -> bool | None:
    workplace = parse_remote(workplace_type)
    return parse_remote(location.get("is_remote")) if workplace is None else workplace


fetcher = Fetcher()
