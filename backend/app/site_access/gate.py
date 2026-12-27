from fastapi import Request
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import RequestResponseEndpoint

from app.site_access.tokens import is_valid_access_token

ACCESS_COOKIE = "site_access"
OPEN_PATHS = {"/api/health", "/api/site-access"}


async def require_site_access(request: Request, call_next: RequestResponseEndpoint) -> Response:
    if request.url.path not in OPEN_PATHS and not has_site_access(request):
        # Not 401, which the pages read as "logged out of the account".
        return JSONResponse({"detail": "Site password required"}, status_code=403)
    return await call_next(request)


def has_site_access(request: Request) -> bool:
    return is_valid_access_token(request.cookies.get(ACCESS_COOKIE, ""))
