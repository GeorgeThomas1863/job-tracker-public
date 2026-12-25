from functools import partial
from typing import Any
from urllib.parse import quote

from app.scrapers.base import Board, BoardError, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    collect_country_codes,
    join_html,
    join_parts,
    join_places,
    read_source_id,
    salary_from_text,
)
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_object,
    read_rows,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import (
    PATH_SEGMENT,
    fetch_guarded_json,
    require_match,
)
from app.scrapers.text import html_to_text, parse_date

PAGE_SIZE = 100
CONFIG_URL = "https://myjobs.adp.com/public/staffing/v1/career-site"
LIST_URL = (
    "https://my.adp.com/myadp_prefix/mycareer/public/staffing/v1/job-requisitions/"
    "apply-custom-filters"
)
SELECT_FIELDS = (
    "reqId,jobTitle,publishedJobTitle,jobDescription,jobQualifications,postingDate,"
    "requisitionLocations"
)


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        token = await _fetch_token(http, board)
        return await walk_pages(partial(_load_page, http, board, token), board, delay=0.5)


async def _fetch_token(http: HttpClient, board: Board) -> str:
    require_match(PATH_SEGMENT, board.board_id, "ADP MyJobs board ID")
    data = await _fetch_data(http, f"{CONFIG_URL}/{board.board_id}")
    token = read_object(data, board).get("myJobsToken")
    if not isinstance(token, str) or not token:
        raise BoardError(f"adpcx {board.board_id}: career site has no myJobsToken")
    return token


async def _load_page(http: HttpClient, board: Board, token: str, page: int) -> ListingPage:
    url = (
        f"{LIST_URL}?$select={SELECT_FIELDS}&$top={PAGE_SIZE}&$skip={page * PAGE_SIZE}"
        "&$filter=&tz=America/New_York"
    )
    headers = {"myjobstoken": token, "rolecode": "manager", "Referer": "https://myjobs.adp.com/"}
    data = await _fetch_data(http, url, headers=headers)
    rows = read_rows(data, "jobRequisitions", board)
    total = read_total(data, "count", board)
    if not rows and not total:
        raise BoardError(
            f"adpcx {board.board_id}: empty list with count 0, which ADP also sends to a "
            "client it has flagged as a bot"
        )
    jobs_url = f"https://myjobs.adp.com/{board.board_id}/cx/job-details"
    return build_page(rows, partial(_parse_job, jobs_url=jobs_url), board, total=total)


async def _fetch_data(http: HttpClient, url: str, **options: Any) -> Any:
    # ADP answers a client that imitates a browser with a fake empty list.
    return await fetch_guarded_json(http, url, impersonate=None, **options)


def _parse_job(row: dict, jobs_url: str) -> ListedJob:
    source_id = read_source_id(row.get("reqId"))
    addresses = [place.get("address") or {} for place in row.get("requisitionLocations") or []]
    description = join_html([row.get("jobDescription"), row.get("jobQualifications")])
    countries = [(address.get("country") or {}).get("codeValue") for address in addresses]
    return ListedJob(
        source_id=source_id,
        url=f"{jobs_url}?reqId={quote(source_id, safe='')}",
        title=html_to_text(row.get("publishedJobTitle") or row.get("jobTitle")),
        location=join_places(_read_place(address) for address in addresses),
        country_codes=collect_country_codes(*countries),
        salary=salary_from_text(description),
        posted_at=parse_date(row.get("postingDate")),
        description=description or None,
    )


def _read_place(address: dict) -> str | None:
    region = address.get("countrySubdivisionLevel1") or {}
    country = address.get("country") or {}
    return join_parts(address.get("cityName"), region.get("codeValue"), country.get("longName"))


fetcher = Fetcher()
