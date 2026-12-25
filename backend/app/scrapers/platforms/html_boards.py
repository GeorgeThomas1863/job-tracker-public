"""Reads what careers sites that answer with web pages have in common."""

import json
import re
from collections.abc import Callable
from datetime import datetime
from typing import Any

from bs4 import BeautifulSoup, Tag

from app.scrapers.base import Board, BoardError, JobGone, JobPosting
from app.scrapers.platforms.embedded_job import find_embedded_job, read_embedded_posting
from app.scrapers.platforms.listings import read_object
from app.scrapers.platforms.requesting import read_board_link
from app.scrapers.text import html_to_text, optional_text, parse_date

# Ways a page states how many jobs the board has. Each has one group, the number.
RANGE_TOTAL = r"\b(?:results?|showing)\s+\d[\d,]*\s*(?:to|[–-])\s*\d[\d,]*\s+of\s+(\d[\d,]*)"
OF_TOTAL = r"\bof\s+([\d,]+)\s+(?:jobs|positions|results)\b"
OPEN_TOTAL = r"\b([\d,]+)\s+(?:open|available)\s+(?:jobs|positions|openings)\b"
EVERY_TOTAL = (RANGE_TOTAL, OF_TOTAL, OPEN_TOTAL)
# Matches up to the value of the script a Next.js site keeps its page's state in.
NEXT_DATA = r"<script\b[^>]*\bid=[\"']?__NEXT_DATA__\b[^>]*>"
NO_JOBS = re.compile(r"\bno (?:jobs|results)\b|\b0\s+(?:jobs|results)\b", re.IGNORECASE)
REMOVED = re.compile(
    r"\b(?:job|position|posting)(?: you are trying to access)? (?:is |has been )?"
    r"(?:no longer (?:available|accepting applications)\b)|\bjob has been removed\b",
    re.IGNORECASE,
)


def read_total_in_text(text: str, *patterns: str) -> int | None:
    match = re.search("|".join(patterns), text, re.IGNORECASE)
    if not match:
        return None
    for value in match.groups():
        if value:
            return int(value.replace(",", ""))
    return None


def says_no_jobs(text: str) -> bool:
    return NO_JOBS.search(text) is not None


def raise_if_removed(text: str, url: str) -> None:
    """Only for a page without a description: a live posting may use the same words."""
    if REMOVED.search(text):
        raise JobGone(f"Posting is no longer available: {url}")


def read_html_posting(html: str, url: str, selector: str) -> JobPosting:
    """A posting read from its embedded job, or else from the elements at selector."""
    embedded = find_embedded_job(html)
    if embedded and html_to_text(embedded.get("description")):
        return read_embedded_posting(html, url)
    soup = BeautifulSoup(html, "html.parser")
    description = read_description(soup, selector)
    if not description:
        raise_if_removed(soup.get_text(" "), url)
        raise BoardError(f"Missing job description or blocked posting: {url}")
    return JobPosting(description)


def read_description(soup: BeautifulSoup, selector: str) -> str:
    blocks = []
    for element in soup.select(selector):
        text = html_to_text(str(element))
        if text:
            blocks.append(text)
    return "\n\n".join(blocks)


def read_job_link(link: Tag | None, origin: str) -> str:
    """The full address of the job link a listing row holds."""
    if link is None or not link.get("href"):
        raise ValueError("missing job link")
    return read_board_link(str(link["href"]), origin)


def select_text(node: BeautifulSoup | Tag, selector: str) -> str | None:
    element = node.select_one(selector)
    return optional_text(str(element)) if element else None


def select_date_text(node: Tag, selector: str) -> str | None:
    element = node.select_one(selector)
    return element.get("datetime") or element.get_text(strip=True) if element else None


def select_date(node: Tag, selector: str) -> datetime | None:
    return parse_date(select_date_text(node, selector))


def find_job_rows(
    soup: BeautifulSoup, read_job_key: Callable[[str], str | None], row_selector: str
) -> list[Tag]:
    """One link for each job, and the result rows that hold no job link."""
    links: dict[str, Tag] = {}
    for link in soup.select("a[href]"):
        key = read_job_key(str(link["href"]))
        if key:
            links.setdefault(key, link)
    rows = list(links.values())
    for row in soup.select(row_selector):
        if not any(read_job_key(str(link["href"])) for link in row.select("a[href]")):
            rows.append(row)
    return rows


def read_next_page_props(html: str, url: str, board: Board) -> dict:
    state = read_script_object(html, NEXT_DATA, url)
    return read_object(read_object(state.get("props"), board).get("pageProps"), board)


def read_script_object(html: str, marker: str | re.Pattern, url: str) -> dict:
    data = read_script_value(html, marker, url)
    if not isinstance(data, dict):
        raise BoardError(f"Page state is not an object: {url}")
    return data


def read_script_value(html: str, marker: str | re.Pattern, url: str) -> Any:
    """The JSON value a page's script holds right after marker."""
    match = re.search(marker, html)
    if match is None:
        raise BoardError(f"Missing page state (blocked or unsupported page): {url}")
    start = len(html) - len(html[match.end() :].lstrip())
    try:
        value, _ = json.JSONDecoder().raw_decode(html, start)
    except ValueError as error:
        raise BoardError(f"Malformed page state: {url}") from error
    return value
