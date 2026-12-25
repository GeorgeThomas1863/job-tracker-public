"""Reads one Avature job page, and the labeled fields Avature pages share."""

import re
from datetime import datetime

from bs4 import BeautifulSoup, Tag

from app.scrapers.base import BoardError, JobPosting
from app.scrapers.http import HttpClient
from app.scrapers.platforms.embedded_job import find_embedded_job, read_embedded_posting
from app.scrapers.platforms.fields import join_parts
from app.scrapers.platforms.html_boards import raise_if_removed, read_description, select_text
from app.scrapers.platforms.requesting import fetch_guarded_html
from app.scrapers.text import html_to_text, optional_text, parse_date


async def fetch_page(http: HttpClient, url: str) -> str:
    return await fetch_guarded_html(http, url, follow_same_host=True)


def parse_posting(html: str, url: str) -> JobPosting:
    if find_embedded_job(html):
        return read_embedded_posting(html, url)
    soup = BeautifulSoup(html, "html.parser")
    description = read_description(soup, "article.article--details")
    if not description:
        raise_if_removed(soup.get_text(" "), url)
        raise BoardError(f"Missing Avature job description: {url}")
    fields = read_fields(soup)
    return JobPosting(
        description,
        posted_at=parse_avature_date(fields.get("posting date") or fields.get("date posted")),
        location=fields.get("locations")
        or fields.get("location")
        or select_text(soup, ".field--locations")
        or join_parts(fields.get("city"), fields.get("state"), fields.get("country")),
        salary=read_pay(fields),
    )


def read_fields(soup: BeautifulSoup | Tag) -> dict[str, str]:
    fields = {}
    for label in soup.select(".article__content__view__field__label"):
        value = label.find_next_sibling(class_="article__content__view__field__value")
        if value:
            fields[label.get_text(strip=True).lower()] = html_to_text(str(value))
    return fields


def read_pay(fields: dict[str, str]) -> str | None:
    return optional_text(fields.get("salary") or fields.get("pay range"))


def parse_avature_date(value: str | None) -> datetime | None:
    if value:
        value = re.sub(r"^Posted\s+", "", value, flags=re.IGNORECASE)
        if re.fullmatch(r"\d{1,2}-[A-Za-z]{3}-\d{4}", value):
            value = value.replace("-", " ")
    return parse_date(value)
