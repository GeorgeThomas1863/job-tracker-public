from fastapi import APIRouter, Request, Response

from app.auth.routes import client_address, cookie_flags
from app.db import DbSession
from app.schemas.site_access import SiteAccess, SitePasswordRequest
from app.site_access import service
from app.site_access.gate import ACCESS_COOKIE, has_site_access
from app.site_access.tokens import ACCESS_LIFETIME

router = APIRouter(tags=["site access"])


@router.get("/site-access")
async def read_site_access(request: Request) -> SiteAccess:
    return SiteAccess(has_access=has_site_access(request))


@router.post("/site-access")
async def enter_site_password(
    body: SitePasswordRequest, request: Request, response: Response, session: DbSession
) -> SiteAccess:
    token = await service.grant_access(session, body.password, client_address(request))
    lifetime = int(ACCESS_LIFETIME.total_seconds())
    response.set_cookie(ACCESS_COOKIE, token, max_age=lifetime, **cookie_flags())
    return SiteAccess(has_access=True)
