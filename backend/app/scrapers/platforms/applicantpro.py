import re
from functools import partial
from urllib.parse import urlsplit

from bs4 import BeautifulSoup, Tag

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    collect_country_codes,
    join_html,
    require_description,
)
from app.scrapers.platforms.html_boards import (
    raise_if_removed,
    read_job_link,
    read_script_object,
    read_total_in_text,
    select_text,
)
from app.scrapers.platforms.listings import build_listing
from app.scrapers.platforms.requesting import (
    fetch_guarded_html,
    fetch_guarded_json,
    fetch_posting_page,
    require_on_host,
    subdomain_origin,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

# The listing is a piece of a page that the site only hands to its own script.
LISTING_HEADERS = {"X-Requested-With": "XMLHttpRequest"}
LISTING_TOTAL = r"\b([\d,]+)\s+Total\b"
# "Tucker, GA, USA": a card's other lines vary by company and come in any order.
PLACE_LINE = re.compile(r",\s*([A-Z]{3})$")
DOMAIN_ID = re.compile(r"\bdomainId\s*:\s*(\d+)")
JOB_INFO = r"\bjobInfo\s*:\s*(?=\{)"


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        origin = _board_origin(board)
        url = f"{origin}/jobs/view.php?n=jobListings&f=getListings"
        html = await fetch_guarded_html(http, url, headers=LISTING_HEADERS)
        listing = _find_listing(BeautifulSoup(html, "html.parser"), board)
        total = read_total_in_text(select_text(listing, "h1") or "", LISTING_TOTAL)
        rows = listing.select("a.list-group-item")
        return build_listing(rows, partial(_parse_job, origin=origin), board, total)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        origin = _board_origin(board)
        require_on_host(url, origin)
        # The page goes first: the details address also answers for other companies' jobs.
        html = await fetch_posting_page(fetch_guarded_html, http, url)
        details_url = (
            f"{origin}/core/jobs/{_read_domain_id(html, url)}/{int(source_id)}/job-details"
        )
        answer = await fetch_posting_page(fetch_guarded_json, http, details_url)
        return _parse_posting(answer, _read_pay(html, url), details_url)


def _board_origin(board: Board) -> str:
    return subdomain_origin(board.board_id, "applicantpro.com", "ApplicantPro")


def _find_listing(soup: BeautifulSoup, board: Board) -> Tag:
    listing = soup.select_one(".job-listings")
    if listing is None:
        raise BoardError(f"ApplicantPro {board.board_id}: unrecognized or blocked job list")
    return listing


def _parse_job(row: Tag, origin: str) -> ListedJob:
    url = read_job_link(row, origin)
    match = re.fullmatch(r"/jobs/(\d+)(?:\.html)?", urlsplit(url).path)
    if match is None:
        raise ValueError(f"invalid ApplicantPro job link: {url}")
    location, country = _read_place(row)
    return ListedJob(
        source_id=match[1],
        url=url,
        title=select_text(row, "h4"),
        location=location,
        country_codes=collect_country_codes(country),
    )


def _read_place(row: Tag) -> tuple[str | None, str | None]:
    for line in row.select(".listing-details li"):
        text = line.get_text(" ", strip=True)
        match = PLACE_LINE.search(text)
        if match:
            return optional_text(text), match[1]
    return None, None


def _read_domain_id(html: str, url: str) -> str:
    match = DOMAIN_ID.search(html)
    if match is None:
        raise_if_removed(html_to_text(html), url)
        raise BoardError(f"Missing ApplicantPro job page (blocked or unsupported): {url}")
    return match[1]


def _read_pay(html: str, url: str) -> str | None:
    if not re.search(JOB_INFO, html):
        return None
    return optional_text(read_script_object(html, JOB_INFO, url).get("mdiDollar"))


def _parse_posting(answer: object, pay: str | None, url: str) -> JobPosting:
    details = answer.get("data") if isinstance(answer, dict) else None
    if not isinstance(details, dict):
        raise BoardError(f"Missing ApplicantPro job details: {url}")
    description = join_html([details.get("description"), details.get("benefits")])
    require_description(description, "ApplicantPro", url)
    started = str(details.get("startDateRef") or "").replace("-", " ")
    return JobPosting(description, posted_at=parse_date(started), salary=pay)


fetcher = Fetcher()
