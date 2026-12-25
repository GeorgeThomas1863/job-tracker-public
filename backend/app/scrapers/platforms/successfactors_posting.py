"""Reads one SuccessFactors job page."""

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from app.scrapers.base import JobGone, JobPosting
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    join_parts,
    require_description,
)
from app.scrapers.platforms.requesting import fetch_posting_page, fetch_text
from app.scrapers.text import html_to_text, parse_date

LOCALE = "en_US"
# Shown both for removed postings and for live ones asked for in an unknown language.
LOCALE_MESSAGE = (
    "sorry, this position has either been filled or is not available in your browser language."
)
REMOVED_MESSAGES = (
    LOCALE_MESSAGE,
    "sorry, this position is no longer accepting applications.",
    "the job is no longer available.",
)


async def fetch_posting_html(http: HttpClient, url: str) -> str:
    html = await fetch_posting_page(fetch_text, http, url)
    if LOCALE_MESSAGE in html_to_text(html).lower():
        html = await fetch_posting_page(fetch_text, http, _locale_url(url))
    return html


def parse_posting(html: str, source_id: str) -> JobPosting:
    text = html_to_text(html).lower()
    for message in REMOVED_MESSAGES:
        if message in text:
            raise JobGone(f"SuccessFactors posting removed: {source_id}")
    soup = BeautifulSoup(html, "html.parser")
    description = _extract_description(soup)
    require_description(description, "SuccessFactors", source_id)
    return JobPosting(
        description,
        location=join_parts(
            _meta_content(soup, "addressLocality"), _meta_content(soup, "addressRegion")
        ),
        posted_at=parse_date(_meta_content(soup, "datePosted")),
    )


def _locale_url(url: str) -> str:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    query["locale"] = LOCALE
    return urlunsplit(parts._replace(query=urlencode(query)))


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
