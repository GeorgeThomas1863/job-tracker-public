from datetime import datetime

from app.scrapers.base import Board, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    collect_country_codes,
    format_salary_range,
    join_html,
    join_parts,
    join_places,
    parse_remote,
    read_source_id,
    salary_from_text,
    with_period,
)
from app.scrapers.platforms.listings import build_listing, read_rows
from app.scrapers.platforms.requesting import fetch_guarded_json, subdomain_origin
from app.scrapers.text import html_to_text, optional_text, parse_date


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        origin = subdomain_origin(board.board_id, "recruitee.com", "Recruitee")
        data = await fetch_guarded_json(http, f"{origin}/api/offers/", follow_same_host=True)
        return build_listing(read_rows(data, "offers", board), _parse_job, board)


def _parse_job(offer: dict) -> ListedJob:
    places = offer.get("locations") or [offer]
    description = join_html([offer.get("description"), offer.get("requirements")])
    return ListedJob(
        source_id=read_source_id(offer.get("id")),
        url=offer.get("careers_url"),
        title=html_to_text(offer.get("title")),
        department=optional_text(offer.get("department")),
        location=_read_location(offer),
        country_codes=collect_country_codes(*(place.get("country_code") for place in places)),
        is_remote=parse_remote(offer.get("remote")),
        salary=_read_salary(offer.get("salary") or {}) or salary_from_text(description),
        posted_at=_read_posted_at(offer.get("published_at")),
        description=description or None,
    )


def _read_location(offer: dict) -> str | None:
    names = []
    for place in offer.get("locations") or []:
        names.append(join_parts(place.get("city"), place.get("state"), place.get("country")))
    return join_places(names) or optional_text(offer.get("location"))


def _read_salary(pay: dict) -> str | None:
    salary = format_salary_range(pay.get("min"), pay.get("max"), pay.get("currency"))
    return with_period(salary, pay.get("period"))


def _read_posted_at(value: str | None) -> datetime | None:
    # Recruitee writes "2026-12-21 14:58:04 UTC", which parse_date does not read.
    return parse_date(value.removesuffix(" UTC") if value else None)


fetcher = Fetcher()
