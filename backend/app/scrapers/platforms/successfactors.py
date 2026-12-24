import re
from datetime import UTC, datetime
from functools import partial
from urllib.parse import parse_qsl, quote, urlencode, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup, Tag

from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.listings import (
    ListingPage,
    check_job,
    log_skipped_job,
    parse_rows,
    read_object,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import fetch_posting_page, fetch_text, post_json
from app.scrapers.text import html_to_text, is_safe_url, optional_text, parse_date

LOCALE = "en_US"
PAGE_DELAY = 0.15
# Present on sites that load their results from the JSON API instead of the page itself.
API_SITE_MARKER = "j2w.searchResultsUnify"
# Shown both for removed postings and for live ones asked for in an unknown language.
LOCALE_MESSAGE = (
    "sorry, this position has either been filled or is not available in your browser language."
)
REMOVED_MESSAGES = (
    LOCALE_MESSAGE,
    "sorry, this position is no longer accepting applications.",
    "the job is no longer available.",
)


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
        return await walk_pages(load_page, delay=PAGE_DELAY)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        html = await fetch_posting_page(fetch_text, http, url)
        if LOCALE_MESSAGE in html_to_text(html).lower():
            html = await fetch_posting_page(fetch_text, http, _locale_url(url))
        return _parse_posting(html, source_id)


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
    jobs = parse_rows(rows, partial(_parse_api_job, origin=origin), board)
    total = read_total(data, "totalJobs", board)
    return ListingPage(jobs, total, unusable=len(rows) - len(jobs))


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
    jobs: dict[str, ListedJob] = {}
    skipped_links: set[str] = set()
    # Each job's link appears twice, once for wide screens and once for phones.
    for anchor in soup.select("a.jobTitle-link[href]"):
        try:
            job = check_job(_parse_html_job(anchor, origin))
        except ValueError as error:
            log_skipped_job(board, anchor["href"], error)
            skipped_links.add(str(anchor["href"]))
        else:
            jobs.setdefault(job.source_id, job)
    text = soup.get_text(" ", strip=True)
    total = _read_html_total(text)
    is_blank = not jobs and not skipped_links and total is None
    if is_blank and not _is_empty_results_page(soup, text):
        raise BoardError(f"Unrecognized SuccessFactors listing page: {origin}")
    return ListingPage(list(jobs.values()), total, unusable=len(skipped_links))


def _parse_html_job(anchor: Tag, origin: str) -> ListedJob:
    url = urljoin(origin, str(anchor["href"]).split("?")[0].split("#")[0])
    id_match = re.search(r"/job/.*?/(\d+)(?:-[a-z]{2}_[A-Z]{2})?/?$", urlsplit(url).path)
    title = anchor.get_text(" ", strip=True)
    if not id_match or not title:
        raise ValueError("link has no job ID or title")
    if not _is_same_origin(url, origin):
        raise ValueError(f"link leads to another site than {origin}")
    row = anchor.find_parent("tr")
    location = _row_text(row, ".jobLocation")
    return ListedJob(
        source_id=id_match[1],
        url=url,
        title=title,
        location=location,
        posted_at=parse_date(_row_text(row, ".jobDate")),
    )


def _is_same_origin(url: str, origin: str) -> bool:
    link, board = urlsplit(url), urlsplit(origin)
    return (link.scheme, link.netloc.lower()) == (board.scheme, board.netloc.lower())


def _row_text(row: Tag | None, selector: str) -> str | None:
    element = row.select_one(selector) if row else None
    if element is None:
        return None
    return " ".join(element.get_text(" ").split()) or None


def _read_html_total(text: str) -> int | None:
    match = re.search(
        r"(?:results?|showing)\s+\d[\d,]*\s*(?:to|[–-])\s*\d[\d,]*\s+of\s+(\d[\d,]*)",
        text,
        re.IGNORECASE,
    )
    return int(match[1].replace(",", "")) if match else None


def _is_empty_results_page(soup: BeautifulSoup, text: str) -> bool:
    if soup.select_one(".pagination, .searchResults, #searchresults"):
        return True
    empty_notice = r"\bno (?:jobs|results)\b|\b0 (?:jobs|results)\b"
    return re.search(empty_notice, text, re.IGNORECASE) is not None


def _locale_url(url: str) -> str:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    query["locale"] = LOCALE
    return urlunsplit(parts._replace(query=urlencode(query)))


def _parse_posting(html: str, source_id: str) -> JobPosting:
    text = html_to_text(html).lower()
    for message in REMOVED_MESSAGES:
        if message in text:
            raise JobGone(f"SuccessFactors posting removed: {source_id}")
    soup = BeautifulSoup(html, "html.parser")
    description = _extract_description(soup)
    if not description:
        raise BoardError(f"Missing SuccessFactors description: {source_id}")
    location_parts = []
    for name in ("addressLocality", "addressRegion"):
        value = _meta_content(soup, name)
        if value:
            location_parts.append(value)
    return JobPosting(
        description,
        location=", ".join(location_parts) or None,
        posted_at=parse_date(_meta_content(soup, "datePosted")),
    )


def _extract_description(soup: BeautifulSoup) -> str:
    element = soup.select_one('[itemprop="description"]')
    if element:
        return html_to_text(str(element))
    for label in soup.select("span.job-label"):
        sibling = label.find_next_sibling("span")
        if sibling and label.get_text(strip=True) == "Job Description:":
            return html_to_text(str(sibling))
    # Some sites mark nothing: the body is the longest block of the job layout.
    longest = ""
    for block in soup.select(".joblayouttoken .rtltextaligneligible"):
        block_text = html_to_text(str(block))
        if len(block_text) > len(longest):
            longest = block_text
    return longest


def _meta_content(soup: BeautifulSoup, name: str) -> str | None:
    tag = soup.select_one(f'meta[itemprop="{name}"]')
    return str(tag.get("content") or "") or None if tag else None


fetcher = Fetcher()
