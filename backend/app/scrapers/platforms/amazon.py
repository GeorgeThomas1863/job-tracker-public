import json
import logging
import re
from dataclasses import dataclass, replace
from functools import partial
from urllib.parse import urlencode

from app.scrapers.base import Board, BoardError, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    collect_country_codes,
    join_pay_lines,
    join_places,
    join_sections,
    parse_remote,
    read_source_id,
)
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_object,
    read_rows,
    walk_pages,
)
from app.scrapers.platforms.requesting import fetch_json, read_board_link
from app.scrapers.text import html_to_text, optional_text, parse_date

ORIGIN = "https://www.amazon.jobs"
SEARCH_URL = f"{ORIGIN}/en/search.json"
PAGE_SIZE = 100
# Neighbouring pages overlap, so a job closed mid-read does not push another past us.
PAGE_STEP = 90
# One search never returns more results than this.
SEARCH_CAP = 10_000
PAGE_DELAY = 0.5
# Every job has exactly one value of each. A search over the cap is split by them in turn.
SPLIT_FACETS = ("business_category", "category")
COUNTED_FACETS = (*SPLIT_FACETS, "schedule_type_id")
PAY_LINE = re.compile(r"[\d,]+\.\d{2} - [\d,]+\.\d{2} [A-Z]{3} (?:annually|hourly|monthly)")
REMOTE_TYPES = {"VIRTUAL", "REMOTE"}
SECTIONS = (
    (None, "description"),
    ("Basic qualifications", "basic_qualifications"),
    ("Preferred qualifications", "preferred_qualifications"),
)
logger = logging.getLogger(__name__)

Filters = tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Slice:
    """A part of the search small enough to page through."""

    filters: Filters
    count: int


@dataclass
class SearchRead:
    pages: list[tuple[Filters, int]]
    total: int
    pages_read: int = 0


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        read = await _plan_read(http, board)
        listing = await walk_pages(partial(_load_page, http, board, read), board, delay=PAGE_DELAY)
        # The walk's own verdict counts the overlapping rows twice, so it is judged here.
        every_page_read = read.pages_read == len(read.pages)
        listing.is_complete = every_page_read and len(listing.jobs) >= read.total
        if not listing.is_complete:
            logger.warning("amazon: listed %s of %s jobs", len(listing.jobs), read.total)
        return listing


async def _plan_read(http: HttpClient, board: Board) -> SearchRead:
    facets = await _fetch_facets(http, board, ())
    total = max(sum(facets[name].values()) for name in COUNTED_FACETS)
    if not total:
        raise BoardError("amazon: the search counts no jobs")
    pages = []
    for part in await _split_search(http, board, (), facets, SPLIT_FACETS):
        for offset in range(0, min(part.count, SEARCH_CAP), PAGE_STEP):
            pages.append((part.filters, offset))
    return SearchRead(pages, total)


async def _split_search(
    http: HttpClient,
    board: Board,
    filters: Filters,
    facets: dict[str, dict[str, int]],
    splits: tuple[str, ...],
) -> list[Slice]:
    name, deeper = splits[0], splits[1:]
    parts = []
    for value, count in facets[name].items():
        narrowed = (*filters, (name, value))
        if count > SEARCH_CAP and deeper:
            inner = await _fetch_facets(http, board, narrowed)
            parts += await _split_search(http, board, narrowed, inner, deeper)
        else:
            parts.append(Slice(narrowed, count))
    return parts


async def _fetch_facets(
    http: HttpClient, board: Board, filters: Filters
) -> dict[str, dict[str, int]]:
    """How many jobs of a search hold each value of the counted facets."""
    data = await fetch_json(http, _search_url(filters, 0, 1, COUNTED_FACETS))
    found = read_object(read_object(data, board).get("facets"), board)
    facets = {}
    for name in COUNTED_FACETS:
        counts = {}
        for entry in read_rows(found, f"{name}_facet", board):
            counts.update(entry)
        facets[name] = counts
    return facets


def _search_url(filters: Filters, offset: int, limit: int, facets: tuple[str, ...] = ()) -> str:
    query = [("offset", offset), ("result_limit", limit), ("sort", "recent")]
    query += [(f"{name}[]", value) for name, value in filters]
    query += [("facets[]", name) for name in facets]
    return f"{SEARCH_URL}?{urlencode(query)}"


async def _load_page(http: HttpClient, board: Board, read: SearchRead, number: int) -> ListingPage:
    filters, offset = read.pages[number]
    limit = min(PAGE_SIZE, SEARCH_CAP - offset)
    data = read_object(await fetch_json(http, _search_url(filters, offset, limit)), board)
    if data.get("error"):
        raise BoardError(f"amazon: search refused: {data['error']}")
    rows = read_rows(data, "jobs", board)
    read.pages_read += 1
    page = build_page(rows, _parse_job, board, has_next=number + 1 < len(read.pages))
    # Two parts can each have an empty last page. The plan is finite, so no page is a repeat.
    return replace(page, signature=(str(number),))


def _parse_job(job: dict) -> ListedJob:
    places = [json.loads(place) for place in job.get("locations") or []]
    return ListedJob(
        source_id=read_source_id(job.get("id_icims")),
        url=read_board_link(job["job_path"], ORIGIN),
        title=html_to_text(job.get("title")),
        department=optional_text(job.get("job_category")),
        location=_read_location(job, places),
        country_codes=_read_countries(job, places),
        is_remote=_read_remote(places),
        salary=_read_salary(job),
        posted_at=parse_date(job.get("posted_date")),
        description=join_sections(job, SECTIONS),
    )


def _read_location(job: dict, places: list[dict]) -> str | None:
    names = join_places(place.get("normalizedLocation") for place in places)
    return names or optional_text(job.get("normalized_location") or job.get("location"))


def _read_countries(job: dict, places: list[dict]) -> list[str]:
    countries = [place.get("countryIso2a") for place in places]
    return collect_country_codes(*countries) or collect_country_codes(job.get("country_code"))


def _read_remote(places: list[dict]) -> bool | None:
    types = [str(place.get("type") or "").upper() for place in places]
    if REMOTE_TYPES.intersection(types):
        return True
    answers = {parse_remote(kind) for kind in types}
    return False if answers == {False} else None


def _read_salary(job: dict) -> str | None:
    text = html_to_text(job.get("preferred_qualifications"))
    return join_pay_lines(PAY_LINE.findall(text))


fetcher = Fetcher()
