import re
from dataclasses import dataclass
from functools import partial
from typing import Any

from bs4 import BeautifulSoup

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.brassring_posting import parse_posting, read_hidden_json, read_input
from app.scrapers.platforms.fields import join_parts, parse_country_codes, read_source_id
from app.scrapers.platforms.listings import (
    ListingPage,
    build_page,
    read_object,
    read_rows,
    read_total,
    walk_pages,
)
from app.scrapers.platforms.requesting import (
    board_origin,
    fetch_guarded,
    fetch_guarded_html,
    fetch_guarded_json,
    fetch_posting_page,
    read_board_link,
    read_cookies,
    require_on_host,
)
from app.scrapers.text import html_to_text, optional_text

DEFAULT_HOST = "sjobs.brassring.com"
PAGE_DELAY = 0.5
# Sorting by date leaves ties that move between pages; titles keep every job in its place.
SORT_ORDER = "JobTitle"
NOT_PLACES = {"autoreq", "department", "jobtitle"}
PLACE_LABEL = re.compile(r"location|city|town|state|province|country", re.IGNORECASE)


@dataclass(frozen=True)
class Session:
    """What one board's home page hands out for its searches."""

    origin: str
    partner_id: str
    site_id: str
    cookie_value: str
    headers: dict[str, str]
    title_field: str
    shown_fields: list[str]
    open_jobs: int | None


@dataclass(frozen=True)
class Layout:
    """Which of a row's fields hold its title, place and country."""

    title_field: str
    place_fields: list[str]
    country_field: str | None


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        session = await _open_session(http, board)
        layout = await _read_layout(http, session, board)
        load_page = partial(_load_page, http, board, session, layout)
        listing = await walk_pages(load_page, board, delay=PAGE_DELAY, every_row_required=True)
        _require_jobs(listing, session, board)
        return listing

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        require_on_host(url, _origin(board))
        fetch = partial(fetch_guarded_html, discard_cookies=True)
        html = await fetch_posting_page(fetch, http, url)
        return parse_posting(html, url, source_id)


def _origin(board: Board) -> str:
    return board_origin(board.host or DEFAULT_HOST)


async def _open_session(http: HttpClient, board: Board) -> Session:
    match = re.fullmatch(r"(\d+)_(\d+)", board.board_id)
    if match is None:
        raise BoardError(f"Invalid BrassRing board ID: {board.board_id!r}")
    origin = _origin(board)
    url = f"{origin}/TGnewUI/Search/home/Home?partnerid={match[1]}&siteid={match[2]}"
    # The shared client has one cookie jar and BrassRing boards share a host and cookie
    # names, so no BrassRing answer may reach the jar.
    response = await fetch_guarded(http, url, discard_cookies=True)
    soup = BeautifulSoup(response.text, "html.parser")
    search = read_hidden_json(soup, "searchResults", url)
    fields = search.get("JobFieldsToDisplay") or {}
    headers = {
        "Cookie": "; ".join(read_cookies(response)),
        "RFT": read_input(soup, {"name": "__RequestVerificationToken"}, url),
        "X-Requested-With": "XMLHttpRequest",
    }
    return Session(
        origin=origin,
        partner_id=match[1],
        site_id=match[2],
        cookie_value=read_input(soup, {"id": "CookieValue"}, url),
        headers=headers,
        title_field=fields.get("JobTitle") or "jobtitle",
        shown_fields=fields.get("Position3") or [],
        open_jobs=read_total(search, "TotalCount", board),
    )


async def _search(http: HttpClient, session: Session, action: str, body: dict) -> Any:
    return await fetch_guarded_json(
        http,
        f"{session.origin}/TgNewUI/Search/Ajax/{action}",
        method="POST",
        json=body,
        headers=session.headers,
        discard_cookies=True,
    )


async def _read_layout(http: HttpClient, session: Session, board: Board) -> Layout:
    """Only the first search names the fields, in its filters."""
    body = {
        "PartnerId": session.partner_id,
        "SiteId": session.site_id,
        "Keyword": "",
        "Location": "",
        "KeywordCustomSolrFields": "",
        "LocationCustomSolrFields": "",
        "TurnOffHttps": False,
        "Latitude": 0,
        "Longitude": 0,
        "PowerSearchOptions": {"PowerSearchOption": []},
        "encryptedsessionvalue": session.cookie_value,
    }
    data = read_object(await _search(http, session, "MatchedJobs", body), board)
    facets = (data.get("Facets") or {}).get("Facet") or []
    labels = {facet.get("Name"): str(facet.get("Description") or "") for facet in facets}
    places = []
    for field in session.shown_fields:
        is_labelled_otherwise = field in labels and not PLACE_LABEL.search(labels[field])
        if field not in NOT_PLACES | {session.title_field} and not is_labelled_otherwise:
            places.append(field)
    countries = [name for name, label in labels.items() if label.strip().lower() == "country"]
    return Layout(session.title_field, places, countries[0] if countries else None)


async def _load_page(
    http: HttpClient, board: Board, session: Session, layout: Layout, page: int
) -> ListingPage:
    body = {
        "partnerId": session.partner_id,
        "siteId": session.site_id,
        "keyword": "",
        "location": "",
        "keywordCustomSolrFields": "",
        "locationCustomSolrFields": "",
        "Latitude": 0,
        "Longitude": 0,
        "facetfilterfields": {"Facet": []},
        "powersearchoptions": {"PowerSearchOption": []},
        "SortType": SORT_ORDER,
        "pageNumber": page + 1,
        "encryptedSessionValue": session.cookie_value,
    }
    answer = await _search(http, session, "ProcessSortAndShowMoreJobs", body)
    data = read_object(answer, board)
    rows = read_rows(data.get("Jobs"), "Job", board)
    total = read_total(data, "JobsCount", board)
    parse = partial(_parse_job, layout=layout, origin=session.origin)
    return build_page(rows, parse, board, total=total)


def _parse_job(row: dict, layout: Layout, origin: str) -> ListedJob:
    answers = {question["QuestionName"]: question.get("Value") for question in row["Questions"]}
    if not row.get("Link"):
        raise ValueError("missing job link")
    title = answers.get(layout.title_field) or answers.get("jobtitle")
    places = [optional_text(answers.get(field)) for field in layout.place_fields]
    return ListedJob(
        source_id=read_source_id(answers.get("reqid")),
        url=read_board_link(row["Link"], origin),
        title=html_to_text(title),
        department=optional_text(answers.get("department")),
        location=join_parts(*places),
        country_codes=parse_country_codes(optional_text(answers.get(layout.country_field))),
    )


def _require_jobs(listing: BoardListing, session: Session, board: Board) -> None:
    """A search with a broken session answers zero jobs, as if the board were empty."""
    if not listing.jobs and session.open_jobs != 0:
        raise BoardError(
            f"BrassRing {board.board_id}: search gave no jobs, home page counts {session.open_jobs}"
        )


fetcher = Fetcher()
