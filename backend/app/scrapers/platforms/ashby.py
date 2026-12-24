import logging

from curl_cffi.requests.exceptions import Timeout

from app.scrapers.base import Board, BoardError, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import parse_country_codes, parse_remote, read_source_id
from app.scrapers.platforms.listings import build_listing, read_rows
from app.scrapers.platforms.requesting import fetch_json
from app.scrapers.text import html_to_text, optional_text, parse_date

logger = logging.getLogger(__name__)


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        data = await fetch_board(board, http)
        return build_listing(read_rows(data, "jobs", board), parse_job, board)


async def fetch_board(board: Board, http: HttpClient) -> dict:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{board.board_id}"
    try:
        return await fetch_json(http, f"{url}?includeCompensation=true")
    except BoardError as error:
        if not isinstance(error.__cause__, Timeout):
            raise
        logger.warning("Ashby %s timed out; retrying without compensation", board.board_id)
        return await fetch_json(http, url)


def parse_job(job: dict) -> ListedJob:
    address = (job.get("address") or {}).get("postalAddress") or {}
    compensation = job.get("compensation") or {}
    return ListedJob(
        source_id=read_source_id(job.get("id")),
        url=job.get("jobUrl"),
        title=html_to_text(job.get("title")),
        department=optional_text(job.get("department")),
        location=optional_text(job.get("location")),
        country_codes=parse_country_codes(address.get("addressCountry")),
        is_remote=read_remote(job),
        salary=optional_text(compensation.get("scrapeableCompensationSalarySummary")),
        posted_at=parse_date(job.get("publishedAt")),
        description=html_to_text(job.get("descriptionPlain") or job.get("descriptionHtml")),
    )


def read_remote(job: dict) -> bool | None:
    # Ashby sets isRemote on hybrid jobs too, so the workplace type has to win.
    workplace = parse_remote(job.get("workplaceType"))
    return parse_remote(job.get("isRemote")) if workplace is None else workplace


fetcher = Fetcher()
