"""Reads the schema.org JobPosting that many careers sites embed in a job page."""

import html
import json
import logging
import re
from typing import Any

from bs4 import BeautifulSoup

from app.scrapers.base import BoardError, JobPosting
from app.scrapers.platforms.fields import (
    format_salary_range,
    join_parts,
    join_places,
    with_period,
)
from app.scrapers.text import html_to_text, optional_text, parse_date

JSON_TYPE = re.compile(r"^application/ld\+json", re.IGNORECASE)
BAD_ESCAPE = re.compile(r'\\(?!["\\/bfnrtu])')
ADDRESS_FIELDS = ("addressLocality", "addressRegion", "addressCountry")
logger = logging.getLogger(__name__)


def read_embedded_posting(page: str, url: str) -> JobPosting:
    data = find_embedded_job(page)
    description = html_to_text(_unescape_markup(data.get("description"))) if data else ""
    if not description:
        raise BoardError(f"No embedded job description: {url}")
    return JobPosting(
        description,
        posted_at=parse_date(data.get("datePosted")),
        location=_read_location(data.get("jobLocation")),
        salary=_read_salary(data.get("baseSalary"), url),
        title=_read_title(data.get("title")),
    )


def find_embedded_job(html: str) -> dict | None:
    for script in BeautifulSoup(html, "html.parser").find_all("script", type=JSON_TYPE):
        for node in _list_nodes(_parse_block(script.get_text())):
            if isinstance(node, dict) and node.get("@type") == "JobPosting":
                return node
    return None


def _unescape_markup(description: Any) -> Any:
    # Phenom sites escape the description's own tags a second time.
    if isinstance(description, str) and "<" not in description and "&lt;" in description:
        return html.unescape(description)
    return description


def _read_title(title: Any) -> str | None:
    return optional_text(title) if isinstance(title, str) else None


def _parse_block(text: str) -> Any:
    # Some sites send raw line breaks inside strings, or a backslash before a plain letter.
    for candidate in (text, BAD_ESCAPE.sub(r"\\\\", text)):
        try:
            return json.loads(candidate, strict=False)
        except ValueError:
            continue
    return None


def _list_nodes(block: Any) -> list:
    if isinstance(block, dict):
        return [block, *(block.get("@graph") or [])]
    return block if isinstance(block, list) else []


def _read_location(places: Any) -> str | None:
    if not isinstance(places, list):
        places = [places]
    return join_places(_read_place(place) for place in places)


def _read_place(place: Any) -> str | None:
    address = place.get("address") if isinstance(place, dict) else None
    if not isinstance(address, dict):
        return optional_text(address) if isinstance(address, str) else None
    parts = []
    for field in ADDRESS_FIELDS:
        value = address.get(field)
        parts.append(value.get("name") if isinstance(value, dict) else value)
    return join_parts(*parts)


def _read_salary(pay: Any, url: str) -> str | None:
    if not isinstance(pay, dict):
        return None
    value = pay.get("value")
    amounts = value if isinstance(value, dict) else {"value": value}
    try:
        salary = format_salary_range(
            amounts.get("minValue") or amounts.get("value"),
            amounts.get("maxValue") or amounts.get("value"),
            pay.get("currency"),
        )
    except (ValueError, TypeError) as error:
        logger.warning("Dropped unreadable pay at %s: %s", url, error)
        return None
    return with_period(salary, amounts.get("unitText"))
