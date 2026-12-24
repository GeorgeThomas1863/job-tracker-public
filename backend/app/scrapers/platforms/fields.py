"""Reads single values out of what a job board sends."""

import re
from typing import Any

import pycountry

from app.scrapers.text import html_to_text

SALARY_RANGE = re.compile(
    r"(?:USD\s*)?\$[\d,]+(?:\.\d{1,2})?k?\s*(?:[-–—]|to)\s*(?:USD\s*)?\$[\d,]+(?:\.\d{1,2})?k?",
    re.IGNORECASE,
)


def read_source_id(value: Any) -> str:
    if not isinstance(value, (str, int)) or not str(value).strip():
        raise ValueError("missing platform job ID")
    return str(value)


def join_html(values: list[str | None]) -> str:
    parts = []
    for value in values:
        part = html_to_text(value)
        if part:
            parts.append(part)
    return "\n\n".join(parts)


def parse_remote(value: str | bool | None) -> bool | None:
    """Reads a site's own remote or workplace field. Location text is read in locations.py."""
    if isinstance(value, bool) or value is None:
        return value
    workplace = re.sub(r"[\s_-]", "", value).lower()
    if workplace == "remote":
        return True
    if workplace in {"hybrid", "onsite", "inoffice", "office"}:
        return False
    return None


def parse_country_codes(country: str | None) -> list[str]:
    if not country:
        return []
    try:
        return [pycountry.countries.lookup(country).alpha_2]
    except LookupError:
        return []


def format_salary_range(
    low: float | str | None, high: float | str | None, currency: str | None = None
) -> str | None:
    if not low or not high or float(low) <= 0 or float(high) <= 0:
        return None
    return f"{format_amount(low)} - {format_amount(high)} {currency or ''}".strip()


def format_amount(amount: float | str) -> str:
    return "$" + f"{float(amount):,.2f}".removesuffix(".00")


def salary_from_text(value: str | None) -> str | None:
    matches = dict.fromkeys(SALARY_RANGE.findall(value or ""))
    return "\n".join(matches) or None
