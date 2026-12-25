"""The Avature layout that draws its results from a JSON list instead of the page."""

import json
import re
from dataclasses import dataclass
from functools import partial
from urllib.parse import urlencode, urlsplit

from bs4 import BeautifulSoup

from app.scrapers.base import Board, BoardError, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.avature_posting import fetch_page
from app.scrapers.platforms.fields import read_source_id
from app.scrapers.platforms.listings import ListingPage, build_page, read_rows, read_total
from app.scrapers.text import html_to_text, parse_date

PAGE_SIZE = 20
SETTING_KEYS = (
    *("uuid", "listType", "layout", "searchMode"),
    *("qtvc", "links", "formId", "searchIndexId"),
)


@dataclass
class Portal:
    """One walk through a portal list, asked for by the number of jobs already sent."""

    http: HttpClient
    board: Board
    base: str
    settings: dict
    offset: int = 0

    async def load_page(self, number: int) -> ListingPage:
        url = _portal_url(self.base, self.settings, self.offset)
        try:
            data = json.loads(await fetch_page(self.http, url))
        except ValueError as error:
            raise BoardError(f"Invalid Avature portal response: {url}") from error
        rows = read_rows(data, "results", self.board)
        self.offset += len(rows)
        total = read_total(data, "total", self.board)
        return build_page(rows, partial(_parse_job, base=self.base), self.board, total=total)


def find_portal_settings(html: str) -> dict | None:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.select("[data-props]"):
        try:
            props = json.loads(str(tag["data-props"]))
        except ValueError as error:
            raise BoardError("Invalid Avature portal settings") from error
        if isinstance(props, dict) and props.get("widgetId") == "searchJobsList":
            portal_id = re.search(r"/portal/(\d+)/", html)
            if not portal_id:
                raise BoardError("Missing Avature portal ID")
            return {"id": portal_id[1], "props": props}
    return None


def _portal_url(base: str, settings: dict, offset: int) -> str:
    params = {
        "hasToIncludePaginationOptions": "true",
        "allowListSorting": "true",
        "fetchJobIdInPeopleLists": "true",
        "offset": str(offset),
        "filters": json.dumps({"search": ""}),
        "sort": "",
        "sortDirection": "DESC",
        "recordsPerPage": str(PAGE_SIZE),
        "token": "",
        "allowFilteringFromUrlParams": "true",
        "dynamicValueConfigs": "[]",
        "shouldAddBase64FileFields": "false",
        "pageUrlParams": "{}",
    }
    for key in SETTING_KEYS:
        value = settings["props"].get(key, "")
        params[key] = json.dumps(value) if key == "links" else str(value)
    origin = urlsplit(base)._replace(path="", query="", fragment="").geturl()
    return f"{origin}/{settings['id']}/_portalList?{urlencode(params)}"


def _parse_job(row: dict, base: str) -> ListedJob:
    source_id = read_source_id(row.get("id"))
    if not source_id.isdecimal():
        raise ValueError(f"Invalid Avature job ID: {source_id!r}")
    fields = row.get("fields") or {}
    return ListedJob(
        source_id,
        f"{base}/JobDetail/{source_id}",
        html_to_text(fields.get("nameWithoutLink", {}).get("stringValue")),
        posted_at=parse_date(fields.get("postedDate", {}).get("stringValue")),
    )
