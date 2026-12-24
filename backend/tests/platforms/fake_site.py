import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

from curl_cffi.requests import Response

from app.scrapers.http import HttpClient

SAMPLES = Path(__file__).parent / "samples"


def fake_site(answer: Callable[..., Response]) -> HttpClient:
    async def request(method: str, url: str, **kwargs: Any) -> Response:
        return answer(method, url, **kwargs)

    client = HttpClient()
    client._session.request = request
    return client


def serving_json(response: object) -> AsyncMock:
    http = AsyncMock(spec=HttpClient)
    http.get_json.return_value = response
    return http


def reply(body: str | dict, status: int = 200, url: str = "https://example.com") -> Response:
    response = Response()
    response.status_code = status
    response.ok = status < 400
    response.url = url
    text = body if isinstance(body, str) else json.dumps(body)
    response.content = text.encode()
    return response


def sample(name: str) -> str:
    return (SAMPLES / name).read_text(encoding="utf-8")
