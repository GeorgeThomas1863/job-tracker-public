import re
from datetime import UTC, datetime
from functools import partial
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup, Tag

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.html_boards import (
    RANGE_TOTAL,
    read_total_in_text,
    says_no_jobs,
    select_text,
)
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_object,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import fetch_text, is_on_host, post_json
from app.scrapers.platforms.successfactors_posting import (
    LOCALE,
    fetch_posting_html,
    parse_posting,
)
from app.scrapers.text import html_to_text, is_safe_url, optional_text, parse_date

PAGE_DELAY = 0.15
# Present on sites that load their results from the JSON API instead of the page itself.
API_SITE_MARKER = "j2w.searchResultsUnify"


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        origin = _board_origin(board)
        first_html = await fetch_text(http, _search_url(origin, 0))
        if API_SITE_MARKER in first_html:
            load_page = partial(_load_api_page, http, board, origin)
        else:
            first_page = _parse_html_page(first_html, board, origin)
            page_size = len(first_page.jobs) + first_page.unusable
            load_page = partial(_load_html_page, http, board, origin, first_html, page_size)
        return await walk_pages(load_page, board, delay=PAGE_DELAY)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        return parse_posting(await fetch_posting_html(http, url), source_id)


def _board_origin(board: Board) -> str:
    if not is_safe_url(board.board_id):
        raise BoardError(f"Invalid SuccessFactors board address: {board.board_id}")
    parts = urlsplit(board.board_id)
    return urlunsplit((parts.scheme, parts.netloc, "", "", ""))


def _search_url(origin: str, offset: int) -> str:
    return f"{origin}/search/?q=&sortColumn=referencedate&sortDirection=desc&startrow={offset}"


async def _load_api_page(http: HttpClient, board: Board, origin: str, page: int) -> ListingPage:
    url = f"{origin}/services/recruiting/v1/jobs"
    body = {
        "keywords": "",
        "locale": LOCALE,
        "location": "",
        "pageNumber": page,
        "sortBy": "recent",
    }
    data = read_object(await post_json(http, url, body), board)
    # The API leaves the result list out of a page past the end.
    if "totalJobs" not in data:
        raise BoardError(f"SuccessFactors search answer has no totalJobs: {url}")
    rows = [entry.get("response") or {} for entry in data.get("jobSearchResult") or []]
    total = read_total(data, "totalJobs", board)
    return build_page(rows, partial(_parse_api_job, origin=origin), board, total=total)


def _parse_api_job(row: dict, origin: str) -> ListedJob:
    if not row.get("id") or not row.get("unifiedStandardTitle"):
        raise ValueError("row has no id or title")
    source_id = str(row["id"])
    title = html_to_text(row["unifiedStandardTitle"])
    # An encoded "/" inside the title part of the link makes the site answer 404.
    slug = quote(title.replace("/", " "), safe="")
    locations = row.get("jobLocationShort") or [None]
    location = optional_text(locations[0])
    return ListedJob(
        source_id=source_id,
        url=f"{origin}/job/{slug}/{quote(source_id, safe='')}-{LOCALE}",
        title=title,
        location=location,
        posted_at=_parse_api_date(row.get("unifiedStandardStart")),
    )


def _parse_api_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%m/%d/%y").replace(tzinfo=UTC)
    except ValueError:
        return parse_date(value)


async def _load_html_page(
    http: HttpClient,
    board: Board,
    origin: str,
    first_html: str,
    page_size: int,
    page: int,
) -> ListingPage:
    html = first_html
    if page:
        html = await fetch_text(http, _search_url(origin, page * page_size))
    return _parse_html_page(html, board, origin)


def _parse_html_page(html: str, board: Board, origin: str) -> ListingPage:
    soup = BeautifulSoup(html, "html.parser")
    # Each job's link appears twice, once for wide screens and once for phones.
    anchors = {}
    for anchor in soup.select("a.jobTitle-link[href]"):
        anchors.setdefault(_bare_link(anchor), anchor)
    text = soup.get_text(" ", strip=True)
    total = read_total_in_text(text, RANGE_TOTAL)
    if not anchors and total is None and not _is_empty_results_page(soup, text):
        raise BoardError(f"Unrecognized SuccessFactors listing page: {origin}")
    parse_job = partial(_parse_html_job, origin=origin)
    return build_page(list(anchors.values()), parse_job, board, total=total)


def _bare_link(anchor: Tag) -> str:
    return str(anchor["href"]).split("?")[0].split("#")[0]


def _parse_html_job(anchor: Tag, origin: str) -> ListedJob:
    url = urljoin(origin, _bare_link(anchor))
    id_match = re.search(r"/job/.*?/(\d+)(?:-[a-z]{2}_[A-Z]{2})?/?$", urlsplit(url).path)
    title = anchor.get_text(" ", strip=True)
    if not id_match or not title:
        raise ValueError("link has no job ID or title")
    if not is_on_host(url, origin):
        raise ValueError(f"link leads to another site than {origin}")
    row = anchor.find_parent("tr")
    return ListedJob(
        source_id=id_match[1],
        url=url,
        title=title,
        location=select_text(row, ".jobLocation") if row else None,
        posted_at=parse_date(select_text(row, ".jobDate") if row else None),
    )


def _is_empty_results_page(soup: BeautifulSoup, text: str) -> bool:
    if soup.select_one(".pagination, .searchResults, #searchresults"):
        return True
    return says_no_jobs(text)


fetcher = Fetcher()
