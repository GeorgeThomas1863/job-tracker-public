"""Reads careers sites that list their jobs only as links in a sitemap."""

import logging
import re
from dataclasses import dataclass, field
from functools import partial
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup

from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.embedded_job import find_embedded_job
from app.scrapers.platforms.fields import join_parts
from app.scrapers.platforms.html_boards import read_html_posting, select_text
from app.scrapers.platforms.phenom_posting import STATE_MARKER, read_phenom_posting
from app.scrapers.platforms.requesting import error_status, fetch_guarded, fetch_posting_page
from app.scrapers.platforms.sitemap_links import (
    RADANCY_LINK,
    JobLink,
    is_english,
    is_on_site,
    read_link,
)
from app.scrapers.platforms.sitemap_xml import (
    decode_sitemap,
    read_entries,
    require_whole_sitemap,
)
from app.scrapers.text import is_safe_url

# Tried in turn until one holds job links. Some sites keep them out of the first.
SITEMAP_NAMES = ("sitemap.xml", "sitemap-jobs.xml", "sitemap.xml.gz")
ABSENT_STATUSES = (403, 404, 410)
MAX_CHILD_SITEMAPS = 200
SITE_TOTAL = re.compile(r'data-total-job-results="(\d+)"')
# For job pages without an embedded job: SuccessFactors (Watco) and Parsons.
TITLE_SELECTOR = '[itemprop="title"], h1.heading-style-h1'
DESCRIPTION_SELECTOR = (
    '[itemprop="description"], '
    '.joblayouttoken span.rtltextaligneligible:not([itemprop="title"]), '
    ".content32_content .w-richtext"
)
logger = logging.getLogger(__name__)


@dataclass
class Sitemap:
    """The job links of one sitemap, and whether all its parts loaded."""

    links: dict[str, JobLink] = field(default_factory=dict)
    is_complete: bool = True


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        base = _board_address(board)
        sitemap = await _find_job_sitemap(http, base, board)
        links = list(sitemap.links.values())
        links.sort(key=lambda link: link.changed_at, reverse=True)
        is_complete = sitemap.is_complete and await _reaches_site_total(http, links)
        return BoardListing([_list_job(link) for link in links], is_complete)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        base = _board_address(board)
        if not is_on_site(url, base):
            raise BoardError(f"Invalid sitemap posting URL: {url}")
        fetch = partial(fetch_guarded, follow_same_host=True)
        response = await fetch_posting_page(fetch, http, url)
        return _read_posting(response.text, url, str(response.url), base)


def _board_address(board: Board) -> str:
    address = board.board_id.rstrip("/")
    if not is_safe_url(address) or urlsplit(address).scheme != "https":
        raise BoardError(f"Invalid sitemap board ID: {board.board_id!r}")
    return address


async def _find_job_sitemap(http: HttpClient, base: str, board: Board) -> Sitemap:
    had_failure = False
    for name in SITEMAP_NAMES:
        try:
            sitemap = await _read_sitemap(http, f"{base}/{name}", base)
        except BoardError as error:
            logger.warning("sitemap %s: %s", board.board_id, error)
            had_failure = had_failure or error_status(error) not in ABSENT_STATUSES
            continue
        if sitemap.links:
            # A sitemap that failed for a passing reason may have held more jobs.
            sitemap.is_complete = sitemap.is_complete and not had_failure
            return sitemap
    raise BoardError(f"sitemap {board.board_id}: no job links in any sitemap")


async def _read_sitemap(http: HttpClient, url: str, base: str) -> Sitemap:
    root, xml = await _fetch_xml(http, url)
    sitemap = Sitemap()
    if root == "urlset":
        _add_links(sitemap, xml, base)
        return sitemap
    children = [location for location, _ in read_entries(xml)]
    sitemap.is_complete = len(children) <= MAX_CHILD_SITEMAPS
    for child in children[:MAX_CHILD_SITEMAPS]:
        await _add_child(http, sitemap, child, base)
    return sitemap


async def _add_child(http: HttpClient, sitemap: Sitemap, url: str, base: str) -> None:
    try:
        if not is_on_site(url, base):
            raise BoardError(f"Child sitemap leaves the board's site: {url}")
        root, xml = await _fetch_xml(http, url)
        if root != "urlset":
            raise BoardError(f"Sitemap index inside a sitemap index: {url}")
    except BoardError as error:
        logger.warning("Missing part of the sitemap: %s", error)
        sitemap.is_complete = False
        return
    _add_links(sitemap, xml, base)


async def _fetch_xml(http: HttpClient, url: str) -> tuple[str, str]:
    """A sitemap's root tag and its text."""
    response = await fetch_guarded(http, url, follow_same_host=True)
    xml = decode_sitemap(response.content, url)
    return require_whole_sitemap(xml, url), xml


def _add_links(sitemap: Sitemap, xml: str, base: str) -> None:
    for url, changed_at in read_entries(xml):
        link = read_link(url, base, changed_at)
        if link is None:
            continue
        known = sitemap.links.get(link.source_id)
        # One job is often listed once for each language.
        if known is None or (is_english(link.url) and not is_english(known.url)):
            sitemap.links[link.source_id] = link


async def _reaches_site_total(http: HttpClient, links: list[JobLink]) -> bool:
    """Radancy sites state their job count, and some cut their sitemap short of it."""
    for link in links:
        if RADANCY_LINK.search(urlsplit(link.url).path.rstrip("/")):
            break
    else:
        return True
    search_url = f"{link.url.split('/job/')[0]}/search-jobs"
    try:
        page = await fetch_guarded(http, search_url, follow_same_host=True)
    except BoardError as error:
        logger.warning("Could not read the site's job count: %s", error)
        return False
    total = SITE_TOTAL.search(page.text)
    if total and len(links) < int(total[1]):
        logger.warning("The sitemap holds %s of %s jobs: %s", len(links), total[1], search_url)
        return False
    return True


def _list_job(link: JobLink) -> ListedJob:
    title = _guess_title(link.title_slug) if link.title_slug else ""
    return ListedJob(link.source_id, link.url, title, is_title_guessed=bool(title))


def _guess_title(slug: str) -> str:
    words = " ".join(part for part in re.split(r"[-_+\s]+", unquote(slug)) if part)
    return words.title() if words.islower() else words


def _read_posting(page: str, url: str, final_url: str, base: str) -> JobPosting:
    try:
        posting = _read_description(page, url)
    except JobGone:
        raise
    except BoardError:
        # A dead link often leads to the job list or the home page.
        if read_link(final_url, base) is None:
            raise JobGone(f"Posting redirects away from the job: {url}") from None
        raise
    soup = BeautifulSoup(page, "html.parser")
    posting.title = posting.title or select_text(soup, TITLE_SELECTOR)
    posting.location = posting.location or _read_remote_location(find_embedded_job(page))
    return posting


def _read_description(page: str, url: str) -> JobPosting:
    try:
        return read_html_posting(page, url, DESCRIPTION_SELECTOR)
    except JobGone:
        raise
    except BoardError:
        # Some Phenom sites leave the job out of the embedded block and the markup.
        if not re.search(STATE_MARKER, page):
            raise
        return read_phenom_posting(page, url)


def _read_remote_location(job: dict | None) -> str | None:
    """A fully remote job names the countries it takes applicants from, not a place."""
    if not job or job.get("jobLocationType") != "TELECOMMUTE":
        return None
    places = job.get("applicantLocationRequirements")
    names = []
    for place in places if isinstance(places, list) else [places]:
        if isinstance(place, dict):
            names.append(place.get("name"))
    return join_parts("Remote", *names)


fetcher = Fetcher()
