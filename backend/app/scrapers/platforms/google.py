import re
from functools import partial

from app.scrapers.base import Board, BoardError, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    collect_country_codes,
    join_places,
    join_sections,
    read_source_id,
    salary_from_text,
)
from app.scrapers.platforms.html_boards import read_script_value
from app.scrapers.platforms.listings import ListingPage, build_page, walk_pages
from app.scrapers.platforms.requesting import fetch_guarded_html
from app.scrapers.text import html_to_text, parse_date

JOBS_URL = "https://www.google.com/about/careers/applications/jobs/results/"
PAGE_DELAY = 1.0
# The search results inside the page, a list: jobs, nothing, total, page size.
SEARCH_DATA = re.compile(r"AF_initDataCallback\(\{key: 'ds:1'.*?data:", re.DOTALL)
# Places of values in one job's list.
JOB_ID, TITLE, RESPONSIBILITIES, QUALIFICATIONS = 0, 1, 3, 4
PLACES, ABOUT, PUBLISHED, NOTICE, LOCATION_NOTE = 9, 10, 12, 15, 18
PLACE_NAME, PLACE_COUNTRY = 0, 5
SECTIONS = (
    (None, ABOUT),
    ("Responsibilities", RESPONSIBILITIES),
    (None, QUALIFICATIONS),
    (None, LOCATION_NOTE),
    (None, NOTICE),
)


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        return await walk_pages(partial(_load_page, http, board), board, delay=PAGE_DELAY)


async def _load_page(http: HttpClient, board: Board, page: int) -> ListingPage:
    url = f"{JOBS_URL}?q=&sort_by=date&page={page + 1}"
    rows, total = _read_search(await fetch_guarded_html(http, url), url)
    return build_page(rows, _parse_job, board, total=total)


def _read_search(html: str, url: str) -> tuple[list, int]:
    data = read_script_value(html, SEARCH_DATA, url)
    try:
        rows, total = data[0] or [], data[2]
    except (TypeError, IndexError, KeyError) as error:
        raise BoardError(f"Malformed Google job data: {url}") from error
    if not isinstance(rows, list) or not isinstance(total, int):
        raise BoardError(f"Unexpected Google job data: {url}")
    return rows, total


def _parse_job(job: list) -> ListedJob:
    # The site leaves trailing values out of some jobs.
    values = dict(enumerate(job))
    source_id = read_source_id(values.get(JOB_ID))
    places = values.get(PLACES) or []
    description = _build_description(values)
    return ListedJob(
        source_id=source_id,
        url=f"{JOBS_URL}{source_id}",
        title=html_to_text(values.get(TITLE)),
        location=join_places(place[PLACE_NAME] for place in places),
        country_codes=collect_country_codes(*(place[PLACE_COUNTRY] for place in places)),
        salary=salary_from_text(description),
        posted_at=parse_date((values.get(PUBLISHED) or [None])[0]),
        description=description or None,
    )


def _build_description(values: dict) -> str:
    texts = {place: _read_html(values, place) for _, place in SECTIONS}
    return join_sections(texts, SECTIONS)


def _read_html(values: dict, place: int) -> str | None:
    """Rich text comes as a pair: nothing, then the HTML."""
    pair = values.get(place)
    return pair[1] if pair and len(pair) > 1 else None


fetcher = Fetcher()
