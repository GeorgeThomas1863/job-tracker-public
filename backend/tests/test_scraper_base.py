from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from curl_cffi.requests import Response
from curl_cffi.requests.exceptions import ConnectionError, HTTPError

from app.scrapers.http import HttpClient
from app.scrapers.text import html_to_text, is_safe_url, parse_date


@pytest.mark.parametrize("value", ["javascript:alert(1)", "file:///tmp/a", "//example.com", ""])
def test_only_absolute_http_links_are_safe(value: str) -> None:
    assert not is_safe_url(value)
    assert is_safe_url("https://example.com/jobs/1")


def test_html_becomes_readable_text_without_executable_contents() -> None:
    html = "<h1>Engineer</h1><p>Build &amp; test.</p><script>bad()</script><style>bad</style>"
    assert html_to_text(html) == "Engineer\nBuild & test."


def test_bold_words_and_links_stay_inside_their_sentence() -> None:
    html = (
        "<p>You will\n build <b>safe</b> and <a href='x'>fast</a> tools.</p><ul><li>One</li></ul>"
    )
    assert html_to_text(html) == "You will build safe and fast tools.\nOne"
    assert html_to_text("Plain\ntext") == "Plain\ntext"


@pytest.mark.parametrize("value", ["2026-12-20", "December 20, 2026", "Posted 3 Days Ago"])
def test_dates_include_workday_relative_dates(value: str) -> None:
    now = datetime(2026, 12, 23, tzinfo=UTC)
    assert parse_date(value, now) == datetime(2026, 12, 20, tzinfo=UTC)
    assert parse_date("not a date", now) is None


async def test_transient_http_failures_retry_three_times(monkeypatch: pytest.MonkeyPatch) -> None:
    client = HttpClient()
    request = AsyncMock(
        side_effect=[response(429), response(503), ConnectionError("offline"), response(200)]
    )
    sleep = AsyncMock()
    monkeypatch.setattr(client._session, "request", request)
    monkeypatch.setattr("app.scrapers.http.asyncio.sleep", sleep)
    async with client:
        assert await client.get_text("https://example.com") == "ok"
    assert [call.args[0] for call in sleep.await_args_list] == [2, 8, 20]


async def test_retry_after_is_obeyed_and_other_client_errors_are_not_retried(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = HttpClient()
    request = AsyncMock(side_effect=[response(429, "12"), response(404)])
    sleep = AsyncMock()
    monkeypatch.setattr(client._session, "request", request)
    monkeypatch.setattr("app.scrapers.http.asyncio.sleep", sleep)
    async with client:
        with pytest.raises(HTTPError):
            await client.get_text("https://example.com")
    sleep.assert_awaited_once_with(12)
    assert request.await_count == 2


async def test_retry_budget_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    client = HttpClient()
    request = AsyncMock(side_effect=[response(503)] * 4)
    monkeypatch.setattr(client._session, "request", request)
    monkeypatch.setattr("app.scrapers.http.asyncio.sleep", AsyncMock())
    async with client:
        with pytest.raises(HTTPError):
            await client.get_text("https://example.com")
    assert request.await_count == 4


async def test_bad_json_is_not_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    client = HttpClient()
    request = AsyncMock(return_value=response(200))
    monkeypatch.setattr(client._session, "request", request)
    async with client:
        with pytest.raises(ValueError):
            await client.get_json("https://example.com")
    assert request.await_count == 1


async def test_neutral_requests_keep_retries_without_changing_other_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = HttpClient()
    request = AsyncMock(side_effect=[response(503), response(200), response(200)])
    monkeypatch.setattr(client._session, "request", request)
    monkeypatch.setattr("app.scrapers.http.asyncio.sleep", AsyncMock())
    async with client:
        await client.get_text("https://example.com", impersonate=None)
        await client.get_text("https://example.com")
    assert client._session.impersonate is None
    assert client._session.allow_redirects == "safe"
    assert [call.kwargs["impersonate"] for call in request.await_args_list] == [
        None,
        None,
        "chrome",
    ]


@pytest.mark.parametrize("retry_after", ["120", "-1", "not a delay"])
async def test_invalid_or_excessive_retry_after_uses_the_normal_delay(
    retry_after: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = HttpClient()
    request = AsyncMock(side_effect=[response(503, retry_after), response(200)])
    sleep = AsyncMock()
    monkeypatch.setattr(client._session, "request", request)
    monkeypatch.setattr("app.scrapers.http.asyncio.sleep", sleep)
    async with client:
        await client.get_text("https://example.com")
    sleep.assert_awaited_once_with(2)


def response(status: int, retry_after: str | None = None) -> Response:
    result = Response()
    result.status_code = status
    result.ok = 200 <= status < 400
    result.url = "https://example.com"
    result.content = b"ok"
    if retry_after is not None:
        result.headers["Retry-After"] = retry_after
    return result
