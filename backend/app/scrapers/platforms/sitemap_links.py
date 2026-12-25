"""Which addresses belong to a sitemap board's site, and which of them are jobs."""

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from app.scrapers.text import is_safe_url

# Words that, before a two-letter country, make a suffix anyone can register under.
SHARED_SECOND_LEVELS = {"ac", "co", "com", "gov", "net", "org"}
# What the path of a job link looks like, first match wins. "title" is only named where the
# link keeps the title apart from the city and the IDs.
RADANCY_LINK = re.compile(r"/job/[^/]+/(?P<title>[^/]+)/\d+/(?P<id>\d+)$")
LINK_SHAPES = (
    RADANCY_LINK,
    # Graphic Packaging
    re.compile(r"/job/\d+/(?P<title>[^/]+)/[^/]+/[^/]+/(?P<id>\d+)$"),
    # SuccessFactors: title and place run together
    re.compile(r"/job/[^/]+/(?P<id>\d{6,})$"),
    # Phenom
    re.compile(r"/job/(?P<id>[^/]*\d[^/]*)/(?P<title>[^/]+)$"),
    # AbbVie
    re.compile(r"/job/(?P<title>[^/]+)-in-[^/]+-jid-(?P<id>\d+)$"),
    # EPAM
    re.compile(r"/vacancy/(?P<title>[^/]+)-(?P<id>blt[a-z0-9]+)(?:_[A-Za-z-]+)?$"),
    # Parsons and Peraton
    re.compile(r"^/jobs/[^/]*?-(?P<id>\d+)-jobs(?:--[^/]*)?$"),
    # ADP, whose other languages rename "jobs"
    re.compile(r"^/[a-z]{2}(?:-[a-z0-9]+)?/[^/]+/(?P<id>\d{5,}|[a-z]{3}\d+)/(?P<title>[^/]+)$"),
    # Dynatrace
    re.compile(r"/jobs/(?P<id>\d+)$"),
    # Sites whose whole slug is the job's ID
    re.compile(r"^/jobs/(?P<id>[^/]*-[^/]*)$"),
)
ENGLISH_PATH = re.compile(r"/en(?:/|$)")


@dataclass(frozen=True)
class JobLink:
    source_id: str
    url: str
    title_slug: str | None
    changed_at: str = ""


def is_on_site(url: str, base: str) -> bool:
    """The board's own host or a sister of it, such as www beside careers."""
    if not is_safe_url(url):
        return False
    site = _site_of(urlsplit(base).hostname)
    host = urlsplit(url).hostname
    return host == site or host.endswith(f".{site}")


def read_link(url: str, base: str, changed_at: str = "") -> JobLink | None:
    if not is_on_site(url, base):
        return None
    path = urlsplit(url).path.rstrip("/")
    for shape in LINK_SHAPES:
        match = shape.search(path)
        if match:
            return JobLink(match["id"], url, match.groupdict().get("title"), changed_at)
    return None


def is_english(url: str) -> bool:
    return ENGLISH_PATH.search(urlsplit(url).path) is not None


def _site_of(host: str) -> str:
    """The host without its first label, unless that would leave a shared suffix."""
    labels = host.split(".")
    if len(labels) < 3:
        return host
    rest = labels[1:]
    is_suffix = len(rest) == 2 and rest[0] in SHARED_SECOND_LEVELS and len(rest[1]) == 2
    return host if is_suffix else ".".join(rest)
