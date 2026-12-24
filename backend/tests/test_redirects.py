from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest
from curl_cffi.requests.exceptions import RequestException

from app.scrapers.http import HttpClient


class Redirector(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(302 if self.path == "/start" else 200)
        self.send_header("Location", "/internal")
        self.send_header("Content-Length", "0")
        self.end_headers()


@pytest.fixture
def local_site() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Redirector)
    Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


async def test_a_redirect_to_an_internal_address_is_refused(local_site, monkeypatch) -> None:
    monkeypatch.setattr("app.scrapers.http.RETRY_DELAYS", ())
    async with HttpClient() as http:
        with pytest.raises(RequestException):
            await http.get_text(f"{local_site}/start")
