"""Requests to job boards. Every failure comes out as a BoardError."""

from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from typing import Any
from urllib.parse import urlsplit

from curl_cffi.requests.exceptions import HTTPError, RequestException

from app.scrapers.base import BoardError, JobGone
from app.scrapers.http import HttpClient
from app.scrapers.text import is_safe_url

GONE_STATUSES = {404, 410}


async def fetch_json(http: HttpClient, url: str, **kwargs: Any) -> Any:
    with _board_errors(url):
        return await http.get_json(url, **kwargs)


async def post_json(http: HttpClient, url: str, body: dict) -> Any:
    with _board_errors(url):
        return await http.post_json(url, json=body)


async def fetch_text(http: HttpClient, url: str) -> str:
    with _board_errors(url):
        return await http.get_text(url)


async def fetch_posting_page[Answer](
    fetch: Callable[[HttpClient, str], Awaitable[Answer]], http: HttpClient, url: str
) -> Answer:
    """Fetches one job's own page, telling a removed posting apart from a failure."""
    try:
        return await fetch(http, url)
    except BoardError as error:
        cause = error.__cause__
        if isinstance(cause, HTTPError) and cause.response.status_code in GONE_STATUSES:
            raise JobGone(f"Posting removed: {url}") from cause
        raise


def board_origin(host: str | None) -> str:
    origin = f"https://{host}"
    if not host or urlsplit(origin).netloc != host or not is_safe_url(origin):
        raise BoardError(f"Invalid board host: {host!r}")
    return origin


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
