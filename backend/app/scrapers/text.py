import logging
import re
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from app.models.base import utc_now

logger = logging.getLogger(__name__)
BLOCK_TAGS = [
    *("address", "article", "aside", "blockquote", "br", "dd", "div", "dl", "dt", "footer"),
    *("h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li", "main", "ol", "p", "pre"),
    *("section", "table", "td", "th", "tr", "ul"),
]
DATE_FORMATS = (
    "%B %d, %Y",
    "%b %d, %Y",
    "%m/%d/%Y",
    "%Y/%m/%d",
    "%d %B %Y",
    "%d %b %Y",
    "%b %d %Y",
    "%Y-%m-%d %H:%M:%S",
)


def html_to_text(html: str | None) -> str:
    if not html:
        return ""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    # Source line breaks mean nothing in HTML, but plain text keeps its own.
    if soup.find(True):
        for text in soup.find_all(string=True):
            text.replace_with(text.replace("\n", " "))
    for tag in soup(BLOCK_TAGS):
        tag.insert_before("\n")
        tag.insert_after("\n")
    lines: list[str] = []
    for line in soup.get_text().splitlines():
        clean = " ".join(line.split())
        if clean:
            lines.append(clean)
    return strip_nul("\n".join(lines))


def optional_text(html: str | None) -> str | None:
    return html_to_text(html) or None


def strip_nul(value: str | None) -> str | None:
    """Postgres refuses the NUL character in text."""
    return None if value is None else value.replace("\x00", "")


def is_safe_url(value: str | None) -> bool:
    if not value or any(ord(character) < 32 for character in value):
        return False
    try:
        parts = urlsplit(value)
        return parts.scheme.lower() in {"http", "https"} and bool(parts.hostname)
    except ValueError:
        return False


def parse_date(
    value: str | datetime | date | float | None, now: datetime | None = None
) -> datetime | None:
    if value is None or value == "":
        return None
    parsed = _read_date(value, now or utc_now())
    if parsed is None:
        logger.warning("Dropped unreadable date %r", value)
    return parsed


def _read_date(value: str | datetime | date | float, now: datetime) -> datetime | None:
    if isinstance(value, datetime):
        return _utc(value)
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time(), UTC)
    if isinstance(value, (int, float)):
        return _timestamp(value)
    text = value.strip()
    relative = _relative_date(text, now)
    if relative is not None:
        return relative
    try:
        return _utc(datetime.fromisoformat(text))
    except ValueError:
        return _formatted_date(text)


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _timestamp(value: float) -> datetime | None:
    try:
        seconds = value / 1000 if abs(value) >= 100_000_000_000 else value
        return datetime.fromtimestamp(seconds, UTC)
    except (ValueError, OverflowError, OSError):
        return None


def _relative_date(value: str, now: datetime) -> datetime | None:
    text = re.sub(r"^posted\s+", "", value, flags=re.IGNORECASE).strip().lower()
    if text in {"today", "just posted", "just now"}:
        return _utc(now)
    if text == "yesterday":
        return _utc(now) - timedelta(days=1)
    match = re.fullmatch(r"(\d+)\+?\s+(day|week|hour|minute)s?\s+ago", text)
    if match is None:
        return None
    units = {"day": "days", "week": "weeks", "hour": "hours", "minute": "minutes"}
    return _utc(now) - timedelta(**{units[match[2]]: int(match[1])})


def _formatted_date(value: str) -> datetime | None:
    for format_string in DATE_FORMATS:
        try:
            return datetime.strptime(value, format_string).replace(tzinfo=UTC)
        except ValueError:
            continue
    try:
        return _utc(parsedate_to_datetime(value))
    except (ValueError, TypeError, OverflowError):
        return None
