import asyncio
import json
import logging
import re

from bs4 import BeautifulSoup

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.embedded_job import find_embedded_job
from app.scrapers.platforms.fields import (
    join_pay_lines,
    join_places,
    join_sections,
    read_source_id,
)
from app.scrapers.platforms.html_boards import read_script_value
from app.scrapers.platforms.listings import build_listing, read_object, read_rows
from app.scrapers.platforms.requesting import (
    fetch_guarded_html,
    fetch_guarded_json,
    fetch_posting_page,
    fetch_text,
    require_on_host,
)
from app.scrapers.platforms.sitemap_xml import require_whole_sitemap
from app.scrapers.text import html_to_text, optional_text, parse_date

ORIGIN = "https://www.metacareers.com"
SEARCH_PAGE = f"{ORIGIN}/jobsearch"
SITEMAP_URL = f"{ORIGIN}/jobsearch/sitemap.xml"
GRAPHQL_URL = f"{ORIGIN}/graphql"
SCRIPT_HOST = "https://static.xx.fbcdn.net/"
# Job pages loaded in quick succession get a login wall instead of the job.
PAGE_DELAY = 3.0
LOGIN_TOKEN = re.compile(r'"LSD",\[\],\{"token":"([^"]+)"')
# The name and ID of the job search query, inside one of the page's scripts.
SEARCH_QUERY = re.compile(
    r'"(CareersJobSearchResults\w*?Query)_\w*RelayOperation"[^;]{0,200}?exports="(\d+)"'
)
SITEMAP_JOB = re.compile(r"<loc>\s*https://www\.metacareers\.com/profile/job_details/(\d+)/?\s*<")
POSTING_SECTIONS = (
    (None, "description"),
    ("Responsibilities", "responsibilities"),
    ("Qualifications", "qualifications"),
)
PAY_DATA = re.compile(r'"public_compensation":')
logger = logging.getLogger(__name__)
_page_turn = asyncio.Lock()


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        rows = await _search_jobs(http, board)
        listing = build_listing(rows, _parse_job, board)
        await _add_unsearchable_jobs(http, listing)
        return listing

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        require_on_host(url, ORIGIN)
        async with _page_turn:
            await asyncio.sleep(PAGE_DELAY)
            html = await fetch_posting_page(fetch_guarded_html, http, url)
        return _parse_posting(html, url)


async def _search_jobs(http: HttpClient, board: Board) -> list[dict]:
    """Every job the site's search returns, the featured ones included, once each."""
    page = await fetch_guarded_html(http, SEARCH_PAGE, follow_same_host=True)
    token = LOGIN_TOKEN.search(page)
    if token is None:
        raise BoardError(f"metacareers: no request token (blocked or changed page): {SEARCH_PAGE}")
    name, query_id = await _find_search_query(http, page)
    data = await _post_search(http, token[1], name, query_id)
    results = read_object(data, board).get("data")
    found = read_object(results, board).get("job_search_with_featured_jobs_v2")
    rows = read_rows(found, "all_jobs", board) + read_rows(found, "featured_jobs", board)
    unique = {}
    for row in rows:
        # A row that is no object is kept, for the listing to skip and count.
        unique[str(row.get("id")) if isinstance(row, dict) else repr(row)] = row
    return list(unique.values())


async def _find_search_query(http: HttpClient, page: str) -> tuple[str, str]:
    for url in _list_scripts(page):
        found = SEARCH_QUERY.search(await fetch_text(http, url))
        if found:
            return found[1], found[2]
    raise BoardError("metacareers: no page script names the job search query")


def _list_scripts(page: str) -> list[str]:
    """The scripts the page loads itself. The search query is in one of its first."""
    soup = BeautifulSoup(page, "html.parser")
    urls = {}
    for tag in soup.select('link[rel="preload"][as="script"][href], script[src]'):
        url = str(tag.get("href") or tag.get("src"))
        if url.startswith(SCRIPT_HOST):
            urls[url] = None
    return list(urls)


async def _post_search(http: HttpClient, token: str, name: str, query_id: str) -> object:
    form = {
        "lsd": token,
        "__a": "1",
        "fb_api_caller_class": "RelayModern",
        "fb_api_req_friendly_name": name,
        "doc_id": query_id,
        "variables": json.dumps({"search_input": {}}),
    }
    headers = {"x-fb-lsd": token, "Origin": ORIGIN, "Referer": SEARCH_PAGE}
    return await fetch_guarded_json(http, GRAPHQL_URL, method="POST", data=form, headers=headers)


def _parse_job(row: dict) -> ListedJob:
    source_id = read_source_id(row.get("id"))
    return ListedJob(
        source_id=source_id,
        url=_job_url(source_id),
        title=html_to_text(row.get("title")),
        department=optional_text(", ".join(row.get("teams") or [])),
        location=join_places(row.get("locations") or []),
    )


def _job_url(source_id: str) -> str:
    return f"{ORIGIN}/profile/job_details/{source_id}/"


async def _add_unsearchable_jobs(http: HttpClient, listing: BoardListing) -> None:
    """Adds the open jobs that only the sitemap names. Their pages give the titles later."""
    try:
        sitemap_ids = await _read_sitemap_ids(http)
    except BoardError:
        logger.exception("metacareers: the listing lacks the jobs only the sitemap names")
        listing.is_complete = False
        return
    searched = {job.source_id for job in listing.jobs}
    for source_id in sitemap_ids:
        if source_id not in searched:
            listing.jobs.append(ListedJob(source_id, _job_url(source_id), title=""))


async def _read_sitemap_ids(http: HttpClient) -> list[str]:
    xml = await fetch_guarded_html(http, SITEMAP_URL)
    require_whole_sitemap(xml, SITEMAP_URL)
    ids = SITEMAP_JOB.findall(xml)
    if not ids:
        raise BoardError(f"metacareers: no jobs in the sitemap: {SITEMAP_URL}")
    return list(dict.fromkeys(ids))


def _parse_posting(html: str, url: str) -> JobPosting:
    job = find_embedded_job(html)
    if not job or not html_to_text(job.get("description")):
        raise BoardError(f"No job on the page, likely a login wall: {url}")
    return JobPosting(
        join_sections(job, POSTING_SECTIONS),
        posted_at=parse_date(job.get("datePosted")),
        location=_read_location(job),
        salary=_read_salary(html, url),
        title=optional_text(job.get("title")),
    )


def _read_location(job: dict) -> str | None:
    places = job.get("jobLocation") or []
    return join_places(place.get("name") for place in places if isinstance(place, dict))


def _read_salary(html: str, url: str) -> str | None:
    if not PAY_DATA.search(html):
        return None
    ranges = []
    try:
        for entry in read_script_value(html, PAY_DATA, url):
            low = entry.get("compensation_amount_minimum")
            high = entry.get("compensation_amount_maximum")
            if low and high:
                ranges.append(f"{low} - {high}")
    except (BoardError, TypeError, AttributeError) as error:
        logger.warning("Dropped unreadable pay at %s: %s", url, error)
        return None
    return join_pay_lines(ranges)


fetcher = Fetcher()
