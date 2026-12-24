from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response
from starlette.datastructures import Headers
from starlette.middleware.base import RequestResponseEndpoint
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import get_settings

MAX_BODY_MB = 6
MAX_BODY_BYTES = MAX_BODY_MB * 1024 * 1024
BODY_TOO_LARGE = f"The request is over {MAX_BODY_MB} MB"


async def check_origin(request: Request, call_next: RequestResponseEndpoint) -> Response:
    if (
        request.method not in {"GET", "HEAD", "OPTIONS"}
        and request.headers.get("origin") != get_settings().app_origin
    ):
        return JSONResponse({"detail": "Invalid request origin"}, status_code=403)
    return await call_next(request)


class BodyLimit:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
        elif _declared_length(scope) > MAX_BODY_BYTES:
            response = JSONResponse({"detail": BODY_TOO_LARGE}, status_code=413)
            await response(scope, receive, send)
        else:
            await self.app(scope, _count_body(receive), send)


def _declared_length(scope: Scope) -> int:
    value = Headers(scope=scope).get("content-length", "")
    return int(value) if value.isdecimal() else 0


def _count_body(receive: Receive) -> Receive:
    total = 0

    async def counted_receive() -> Message:
        nonlocal total
        message = await receive()
        total += len(message.get("body", b""))
        if total > MAX_BODY_BYTES:
            raise HTTPException(413, BODY_TOO_LARGE)
        return message

    return counted_receive
