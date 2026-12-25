import re
from functools import partial
from urllib.parse import unquote

from bs4 import BeautifulSoup

from app.scrapers.base import Board, BoardError, BoardListing, JobPosting
from app.scrapers.http import HttpClient
from app.scrapers.platforms.embedded_job import find_embedded_job, read_embedded_posting
from app.scrapers.platforms.fields import join_html
from app.scrapers.platforms.html_boards import raise_if_removed
from app.scrapers.platforms.listings import ListingPage, build_page, walk_pages
from app.scrapers.platforms.requesting import (
    board_origin,
    fetch_guarded_html,
    fetch_posting_page,
)
from app.scrapers.platforms.taleo_stream import (
    parse_job_tokens,
    posting_url,
    read_reported_total,
    read_token_rows,
    unwrap_stream,
)
from app.scrapers.text import html_to_text

DESCRIPTION = re.compile(r"requisitionDescriptionInterface|job_?description", re.IGNORECASE)


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        base = _board_url(board)
        # The search page sets the session the job search needs.
        await fetch_guarded_html(http, f"{base}/jobsearch.ftl?lang=en")
        return await walk_pages(partial(_load_page, http, board, base), board, delay=0.5)

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        detail_url = posting_url(_board_url(board), source_id)
        html = await fetch_posting_page(fetch_guarded_html, http, detail_url)
        return _parse_posting(html, detail_url)


def _board_url(board: Board) -> str:
    match = re.fullmatch(
        r"([a-z0-9]+(?:-[a-z0-9]+)*)/([A-Za-z0-9_]+(?:[-.][A-Za-z0-9_]+)*)", board.board_id
    )
    if not match:
        raise BoardError(f"Invalid Taleo board ID: {board.board_id!r}")
    host = f"{match[1]}.taleo.net"
    if board.host is not None and board.host.lower() != host:
        raise BoardError(f"Taleo host does not match board ID: {board.host!r}")
    return f"{board_origin(host)}/careersection/{match[2]}"


async def _load_page(http: HttpClient, board: Board, base: str, page: int) -> ListingPage:
    url = f"{base}/jobsearch.ajax"
    answer = await fetch_guarded_html(http, url, method="POST", data=_page_form(page))
    stream = unwrap_stream(answer)
    if "requisitionListInterface!|!" not in stream:
        raise BoardError(f"Unrecognized Taleo listing answer: {board.board_id}")
    total = read_reported_total(stream)
    parse_job = partial(parse_job_tokens, base=base)
    result = build_page(read_token_rows(stream), parse_job, board, total=total)
    # An empty later page only means the board has run out.
    if page == 0 and not result.jobs and total != 0:
        raise BoardError(f"No usable Taleo listing rows: {board.board_id}")
    return result


def _page_form(page: int) -> dict[str, str]:
    form = {
        "ftlpageid": "reqListBasicPage",
        "ftlinterfaceid": "requisitionListInterface",
        "ftlcompid": "rlPager" if page else "validateTimeZoneId",
        "jsfCmdId": "rlPager" if page else "validateTimeZoneId",
        "ftlcompclass": "PagerComponent" if page else "InitTimeZoneAction",
        "ftlcallback": "ftlPager_processResponse" if page else "requisition_restoreDatesValues",
        "ftlajaxid": "ftlx2" if page else "ftlx1",
        "lang": "en",
        "tz": "GMT+00:00",
    }
    if page:
        form.update({"iframemode": "1", "rlPager.currentPage": str(page + 1)})
    else:
        form.update(
            {
                "tzname": "UTC",
                "portal": "",
                "ftlhistory": "",
                "ftlPageHistory": "",
                "ftlstate": "",
                "ftlwinscr": "",
                "ftlerrors": "",
            }
        )
    return form


def _parse_posting(html: str, url: str) -> JobPosting:
    if find_embedded_job(html):
        return read_embedded_posting(html, url)
    soup = BeautifulSoup(html, "html.parser")
    # The encoded state comes first: beside it, the page's own elements hold only labels.
    description = _read_history(soup) or _read_elements(soup)
    if description:
        return JobPosting(description)
    raise_if_removed(html_to_text(html), url)
    raise BoardError(f"Missing Taleo description: {url}")


def _read_history(soup: BeautifulSoup) -> str:
    history = soup.find("input", id="initialHistory")
    sections = []
    for token in str(history.get("value", "") if history else "").split("!|!"):
        if token.startswith("!*!") and token not in sections:
            sections.append(token)
    return join_html([unquote(token[3:]) for token in sections]).replace("\\:", ":")


def _read_elements(soup: BeautifulSoup) -> str:
    for node in soup.find_all(["div", "span"], attrs={"id": DESCRIPTION}) + soup.find_all(
        ["div", "span"], class_=DESCRIPTION
    ):
        description = html_to_text(str(node))
        if description:
            return description
    return ""


fetcher = Fetcher()
