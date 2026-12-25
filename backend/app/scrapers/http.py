import asyncio
import logging
from email.utils import parsedate_to_datetime
from types import TracebackType
from typing import Any, Self

from curl_cffi.requests import AsyncSession, Response
from curl_cffi.requests.exceptions import ConnectionError, Timeout

from app.models.base import utc_now

RETRY_DELAYS = (2, 8, 20)
MAX_RETRY_AFTER = 90
MAX_CONNECTIONS = 50
logger = logging.getLogger(__name__)


class HttpClient:
    def __init__(self) -> None:
        # "safe" refuses a redirect to an internal address.
        self._session = AsyncSession(
            timeout=(10, 30),
            max_clients=MAX_CONNECTIONS,
            allow_redirects="safe",
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()

    async def close(self) -> None:
        await self._session.close()

    async def get_json(self, url: str, **kwargs: Any) -> Any:
        response = await self.request("GET", url, **kwargs)
        return response.json()

    async def get_text(self, url: str, **kwargs: Any) -> str:
        response = await self.request("GET", url, **kwargs)
        return response.text

    async def post_json(self, url: str, json: Any, **kwargs: Any) -> Any:
        response = await self.request("POST", url, json=json, **kwargs)
        return response.json()

    async def request(self, method: str, url: str, **kwargs: Any) -> Response:
        kwargs.setdefault("impersonate", "chrome")
        for attempt in range(len(RETRY_DELAYS) + 1):
            response = await self._attempt_request(method, url, attempt, kwargs)
            if response is None:
                continue
            if not _should_retry(response.status_code) or attempt == len(RETRY_DELAYS):
                response.raise_for_status()
                return response
            delay = _retry_delay(response, RETRY_DELAYS[attempt])
            logger.warning(
                "Retrying %s %s after HTTP %s in %s seconds",
                method,
                url,
                response.status_code,
                delay,
            )
            await asyncio.sleep(delay)
        raise RuntimeError(f"HTTP retry loop exhausted for {method} {url}")

    async def _attempt_request(
        self, method: str, url: str, attempt: int, kwargs: dict[str, Any]
    ) -> Response | None:
        try:
            return await self._session.request(method, url, **kwargs)
        except (ConnectionError, Timeout):
            if attempt == len(RETRY_DELAYS):
                raise
            delay = RETRY_DELAYS[attempt]
            logger.warning(
                "Retrying %s %s after a connection failure in %s seconds", method, url, delay
            )
            await asyncio.sleep(delay)
            return None


def _should_retry(status_code: int) -> bool:
    return status_code == 429 or 500 <= status_code <= 599


def _retry_delay(response: Response, fallback: int) -> float:
    value = response.headers.get("Retry-After")
    if value is None:
        return fallback
    try:
        seconds = float(value)
    except ValueError:
        try:
            when = parsedate_to_datetime(value)
            seconds = (when - utc_now()).total_seconds()
        except (ValueError, TypeError, OverflowError):
            return fallback
    if 0 <= seconds <= MAX_RETRY_AFTER:
        return seconds
    return fallback
