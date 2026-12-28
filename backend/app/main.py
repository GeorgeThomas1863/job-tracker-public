from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.admin.routes import router as admin_router
from app.auth.routes import router as auth_router
from app.db import engine
from app.jobs.routes import router as jobs_router
from app.middleware import BodyLimit, check_origin
from app.presets.routes import router as presets_router
from app.profile.routes import router as profile_router
from app.queue import queue_app
from app.site_access.gate import require_site_access
from app.site_access.routes import router as site_access_router


def create_app() -> FastAPI:
    application = FastAPI(lifespan=lifespan)
    for router in (
        site_access_router,
        auth_router,
        profile_router,
        presets_router,
        jobs_router,
        admin_router,
    ):
        application.include_router(router, prefix="/api")
    application.add_exception_handler(RequestValidationError, validation_error)
    # The last one added runs first: origin check, site password, body limit.
    application.add_middleware(BodyLimit)
    application.middleware("http")(require_site_access)
    application.middleware("http")(check_origin)
    application.get("/api/health")(health)
    return application


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    try:
        async with queue_app.open_async():
            yield
    finally:
        await engine.dispose()


async def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    issue = error.errors()[0]
    field = ".".join(str(part) for part in issue["loc"] if part not in ("body", "query"))
    return JSONResponse({"detail": f"{field or 'Request'}: {issue['msg']}."}, status_code=422)


async def health() -> dict[str, str]:
    return {"status": "ok"}


app = create_app()
