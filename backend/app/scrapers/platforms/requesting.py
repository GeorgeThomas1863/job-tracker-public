"""Requests to job boards. Every failure comes out as a BoardError."""

import re
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from typing import Any
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from curl_cffi.requests import Response
from curl_cffi.requests.exceptions import HTTPError, RequestException

from app.scrapers.base import BoardError, JobGone
from app.scrapers.http import HttpClient
from app.scrapers.text import html_to_text, is_safe_url

GONE_STATUSES = {404, 410}
MAX_REDIRECTS = 5
SUBDOMAIN = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")
# A board ID that is safe as one part of an address.
PATH_SEGMENT = re.compile(r"[A-Za-z0-9_-]+")
# JSON and XML answers are data, never a challenge page.
DATA_STARTS = ("{", "[", "<?xml", "<urlset", "<sitemapindex")
CHALLENGE = re.compile(
    r"(?:captcha|human verification|verify your browser|verify you are human|just a moment|"
    r"access denied|aws[- ]waf|please wait while we verify|checking your browser)",
    re.IGNORECASE,
)


async def fetch_json(http: HttpClient, url: str, **kwargs: Any) -> Any:
    with _board_errors(url):
        return await http.get_json(url, **kwargs)


async def post_json(http: HttpClient, url: str, body: dict) -> Any:
    with _board_errors(url):
        return await http.post_json(url, json=body)


async def fetch_text(http: HttpClient, url: str) -> str:
    with _board_errors(url):
        return await http.get_text(url)


async def fetch_guarded_html(http: HttpClient, url: str, **options: Any) -> str:
    response = await fetch_guarded(http, url, **options)
    return response.text


async def fetch_guarded_json(http: HttpClient, url: str, **options: Any) -> Any:
    response = await fetch_guarded(http, url, **options)
    return read_json(response, url)


async def fetch_guarded(
    http: HttpClient,
    url: str,
    *,
    method: str = "GET",
    follow_same_host: bool = False,
    gone_path: str | None = None,
    impersonate: str | None = "chrome",
    **kwargs: Any,
) -> Response:
    """Refuses redirects (or those leaving the host), challenge pages and statuses but 200.

    A redirect to gone_path means the posting was removed.
    """
    origin = url
    for _ in range(MAX_REDIRECTS + 1):
        with _board_errors(url):
            response = await http.request(
                method, url, impersonate=impersonate, allow_redirects=False, **kwargs
            )
        if not 300 <= response.status_code < 400:
            if response.status_code != 200 or _is_challenge(response.text):
                raise BoardError(f"Blocked job board page (HTTP {response.status_code}): {url}")
            return response
        if not follow_same_host:
            raise BoardError(f"Job board redirected instead of answering: {url}")
        url = _redirect_target(response, url, origin, gone_path)
    raise BoardError(f"Too many job board redirects: {origin}")


def read_json(response: Response, url: str) -> Any:
    with _board_errors(url):
        return response.json()


async def fetch_posting_page[Answer](
    fetch: Callable[[HttpClient, str], Awaitable[Answer]], http: HttpClient, url: str
) -> Answer:
    """Fetches one job's own page, telling a removed posting apart from a failure."""
    try:
        return await fetch(http, url)
    except BoardError as error:
        if isinstance(error.__cause__, HTTPError) and error_status(error) in GONE_STATUSES:
            raise JobGone(f"Posting removed: {url}") from error.__cause__
        raise


def error_status(error: BaseException) -> int | None:
    """The HTTP status behind a failed request, if the site answered at all."""
    return getattr(getattr(error.__cause__, "response", None), "status_code", None)


def require_match(pattern: re.Pattern, value: str | None, what: str) -> str:
    """Checks an ID or host before an address is built from it."""
    if not value or not pattern.fullmatch(value):
        raise BoardError(f"Invalid {what}: {value!r}")
    return value


def read_cookies(response: Response) -> list[str]:
    """The name=value pairs a response sets, for a board that sends its own Cookie header.

    Every board shares the client's one cookie jar, so such a board also passes
    discard_cookies=True with each request.
    """
    return [cookie.split(";", 1)[0] for cookie in response.headers.get_list("set-cookie")]


def board_origin(host: str | None) -> str:
    origin = f"https://{host}"
    if not host or urlsplit(origin).netloc != host or not is_safe_url(origin):
        raise BoardError(f"Invalid board host: {host!r}")
    return origin


def subdomain_origin(board_id: str, domain: str, platform_name: str) -> str:
    require_match(SUBDOMAIN, board_id, f"{platform_name} board ID")
    return f"https://{board_id}.{domain}"


def is_on_host(url: str, origin: str) -> bool:
    if not is_safe_url(url):
        return False
    link, board = urlsplit(url), urlsplit(origin)
    same_site = (link.scheme, link.netloc.lower()) == (board.scheme, board.netloc.lower())
    return same_site and not link.username and not link.password


def require_on_host(url: str, origin: str) -> None:
    if not is_on_host(url, origin):
        raise BoardError(f"Link leaves board host: {url!r}")


def read_board_link(href: str, origin: str) -> str:
    """The full address of a job link in a listing row."""
    url = urljoin(origin, href)
    if not is_on_host(url, origin):
        raise ValueError(f"Link leaves board host: {url!r}")
    return url


def _redirect_target(response: Response, url: str, origin: str, gone_path: str | None) -> str:
    location = response.headers.get("Location")
    if not location:
        raise BoardError(f"Redirect has no destination: {url}")
    target = urljoin(url, location)
    require_on_host(target, origin)
    if gone_path and urlsplit(target).path.rstrip("/") == gone_path:
        raise JobGone(f"Posting redirects to job list: {url}")
    return target


def _is_challenge(body: str) -> bool:
    if body.lstrip("\ufeff \r\n\t").startswith(DATA_STARTS):
        return False
    title = BeautifulSoup(body, "html.parser").title
    title_text = title.get_text(strip=True) if title else ""
    return (
        "cf-chl-" in body
        or CHALLENGE.match(title_text) is not None
        or CHALLENGE.match(html_to_text(body)) is not None
    )


@contextmanager
def _board_errors(url: str) -> Iterator[None]:
    if not is_safe_url(url):
        raise BoardError(f"Unsafe scraper URL: {url!r}")
    try:
        yield
    except RequestException as error:
        raise BoardError(f"Request failed for {url}: {error}") from error
    except ValueError as error:
        raise BoardError(f"Response is not JSON: {url}") from error
