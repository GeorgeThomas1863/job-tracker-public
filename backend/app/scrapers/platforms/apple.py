import asyncio
import json
import re
from functools import partial

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    collect_country_codes,
    format_salary_range,
    join_parts,
    join_pay_lines,
    join_places,
    join_sections,
    read_source_id,
    require_description,
)
from app.scrapers.platforms.html_boards import read_script_value
from app.scrapers.platforms.listings import ListingPage, build_page, walk_pages
from app.scrapers.platforms.requesting import (
    fetch_guarded_html,
    fetch_posting_page,
    require_on_host,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

ORIGIN = "https://jobs.apple.com"
# Without a location filter the search covers every country.
SEARCH_URL = f"{ORIGIN}/en-us/search?sort=newest&page="
PAGE_DELAY = 0.5
# The site sometimes answers with an empty search for a page that has results.
EMPTY_PAGE_ATTEMPTS = 5
EMPTY_PAGE_DELAY = 1.0
PAGE_DATA = re.compile(r"__staticRouterHydrationData\s*=\s*JSON\.parse\(")
# Retail and pipeline postings have no location suffix, so their page is named by position.
PIPELINE_PREFIX = "PIPE-"
PAY_RANGE = re.compile(r"\$([\d,]+(?:\.\d+)?)\s+and\s+\$([\d,]+(?:\.\d+)?)")
SECTIONS = (
    (None, "jobSummary"),
    ("Description", "description"),
    ("Responsibilities", "responsibilities"),
    ("Minimum Qualifications", "minimumQualifications"),
    ("Preferred Qualifications", "preferredQualifications"),
)


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        return await walk_pages(partial(_load_page, http, board), board, delay=PAGE_DELAY)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        require_on_host(url, ORIGIN)
        fetch = partial(fetch_guarded_html, follow_same_host=True)
        html = await fetch_posting_page(fetch, http, url)
        return _parse_posting(_read_detail(html, url), url)


async def _load_page(http: HttpClient, board: Board, page: int) -> ListingPage:
    url = f"{SEARCH_URL}{page + 1}"
    rows, total = await _fetch_search(http, url)
    if not rows and not page:
        raise BoardError(f"apple: the search stayed empty: {url}")
    return build_page(rows, _parse_job, board, total=total or None)


async def _fetch_search(http: HttpClient, url: str) -> tuple[list, int]:
    for attempt in range(EMPTY_PAGE_ATTEMPTS):
        await asyncio.sleep(EMPTY_PAGE_DELAY * attempt)
        search = _read_search(await fetch_guarded_html(http, url), url)
        if search[0]:
            break
    return search


def _read_search(html: str, url: str) -> tuple[list, int]:
    try:
        search = _read_page_data(html, url)["search"]
        rows, total = search["searchResults"], search["totalRecords"]
    except (KeyError, TypeError) as error:
        raise BoardError(f"apple: missing search results: {url}") from error
    if not isinstance(rows, list) or not isinstance(total, int):
        raise BoardError(f"apple: unexpected search results: {url}")
    return rows, total


def _read_page_data(html: str, url: str) -> dict:
    """What the page's script hands its app, a JSON text inside a JSON string."""
    text = read_script_value(html, PAGE_DATA, url)
    try:
        return json.loads(text)["loaderData"]
    except (ValueError, TypeError, KeyError) as error:
        raise BoardError(f"Malformed Apple page data: {url}") from error


def _parse_job(row: dict) -> ListedJob:
    source_id = read_source_id(row.get("id"))
    places = row.get("locations") or []
    return ListedJob(
        source_id=source_id,
        url=_job_url(row, source_id),
        title=html_to_text(row.get("postingTitle")),
        department=optional_text((row.get("team") or {}).get("teamName")),
        location=_read_location(places),
        country_codes=_read_countries(places),
        is_remote=True if row.get("homeOffice") is True else None,
        posted_at=parse_date(row.get("postDateInGMT")),
    )


def _job_url(row: dict, source_id: str) -> str:
    is_pipeline = source_id.startswith(PIPELINE_PREFIX)
    page_id = read_source_id(row.get("positionId")) if is_pipeline else source_id
    return f"{ORIGIN}/en-us/details/{page_id}/{row['transformedPostingTitle']}"


def _read_location(places: list[dict]) -> str | None:
    names = []
    for place in places:
        parts = (place.get("name"), place.get("stateProvince"), place.get("countryName"))
        names.append(join_parts(*dict.fromkeys(parts)))
    return join_places(names)


def _read_countries(places: list[dict]) -> list[str]:
    codes = []
    for place in places:
        codes.append(str(place.get("countryID") or "").removeprefix("iso-country-"))
    return collect_country_codes(*codes)


def _read_detail(html: str, url: str) -> dict:
    try:
        job = _read_page_data(html, url)["jobDetails"]["jobsData"]
    except (KeyError, TypeError) as error:
        raise BoardError(f"Missing Apple job details: {url}") from error
    if not isinstance(job, dict):
        raise BoardError(f"Unexpected Apple job details: {url}")
    return job


def _parse_posting(job: dict, url: str) -> JobPosting:
    return JobPosting(
        require_description(join_sections(job, SECTIONS), "Apple", url),
        posted_at=parse_date(job.get("postDateInGMT")),
        location=_read_location(job.get("locations") or []),
        salary=_read_salary(job.get("postingFooters") or []),
    )


def _read_salary(footers: list[dict]) -> str | None:
    """The pay ranges the posting's footers state, one line each."""
    ranges = []
    for footer in footers:
        for entries in (footer.get("localizations") or {}).values():
            for entry in entries or []:
                for low, high in PAY_RANGE.findall(html_to_text(entry.get("content"))):
                    pay = format_salary_range(low.replace(",", ""), high.replace(",", ""))
                    ranges.append(pay)
    return join_pay_lines(ranges)


fetcher = Fetcher()
