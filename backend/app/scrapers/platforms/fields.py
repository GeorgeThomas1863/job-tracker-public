"""Reads single values out of what a job board sends."""

import re
from collections.abc import Iterable
from typing import Any

import pycountry

from app.scrapers.base import BoardError
from app.scrapers.text import html_to_text, optional_text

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


def join_sections(values: dict, sections: Iterable[tuple[str | None, object]]) -> str:
    """A description from the sections a job fills in, each under its heading."""
    parts = []
    for heading, key in sections:
        if values.get(key):
            parts += [heading, values[key]]
    return join_html(parts)


def require_description(description: str, platform_name: str, reference: str) -> str:
    """A job page that gives no description is a failed read, not an empty job."""
    if not description:
        raise BoardError(f"Missing {platform_name} description: {reference}")
    return description


def join_parts(*parts: object) -> str | None:
    """One place from its city, region and country, leaving out what is missing."""
    return optional_text(", ".join(str(part) for part in parts if part))


def join_places(names: Iterable[str | None]) -> str | None:
    """Several places as one location, each named once."""
    return optional_text("; ".join(dict.fromkeys(name for name in names if name)))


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


def collect_country_codes(*countries: str | None) -> list[str]:
    codes: dict[str, None] = {}
    for country in countries:
        codes.update(dict.fromkeys(parse_country_codes(country)))
    return list(codes)


def format_salary_range(
    low: float | str | None, high: float | str | None, currency: str | None = None
) -> str | None:
    if not low or not high or float(low) <= 0 or float(high) <= 0:
        return None
    symbol = "$" if currency in (None, "", "USD") else ""
    amounts = dict.fromkeys([symbol + format_amount(low), symbol + format_amount(high)])
    return f"{' - '.join(amounts)} {currency or ''}".strip()


def format_amount(amount: float | str) -> str:
    return f"{float(amount):,.2f}".removesuffix(".00")


def with_period(salary: str | None, period: str | None) -> str | None:
    return f"{salary} ({period})" if salary and period else salary


def salary_from_text(value: str | None) -> str | None:
    return join_pay_lines(SALARY_RANGE.findall(value or ""))


def join_pay_lines(lines: Iterable[str | None]) -> str | None:
    """Several pay ranges as one salary, each named once."""
    return "\n".join(dict.fromkeys(line for line in lines if line)) or None
