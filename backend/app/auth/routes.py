from fastapi import APIRouter, BackgroundTasks, Request, Response

from app.auth import service
from app.auth.dependencies import CurrentLogin, CurrentUser
from app.auth.tokens import SESSION_COOKIE, SESSION_LIFETIME
from app.config import get_settings
from app.db import DbSession
from app.schemas import auth as schemas

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", status_code=201)
async def signup(
    body: schemas.SignupRequest, response: Response, tasks: BackgroundTasks, session: DbSession
) -> schemas.User:
    user, token = await service.signup(session, body, tasks)
    set_session_cookie(response, token)
    return user


@router.post("/verify", status_code=204)
async def verify(body: schemas.TokenRequest, session: DbSession) -> None:
    await service.verify(session, body.token)


@router.post("/resend-verification", status_code=204)
async def resend_verification(user: CurrentUser, session: DbSession) -> None:
    await service.resend_verification(session, user)


@router.post("/login")
async def login(
    body: schemas.LoginRequest, request: Request, response: Response, session: DbSession
) -> schemas.User:
    user, token = await service.login(session, body, client_address(request))
    set_session_cookie(response, token)
    return user


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response, session: DbSession) -> None:
    await service.logout(session, request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE, **cookie_flags())


@router.post("/forgot-password", status_code=204)
async def forgot_password(body: schemas.ForgotPasswordRequest, tasks: BackgroundTasks) -> None:
    # No account lookup before the response, so its timing cannot reveal accounts.
    tasks.add_task(service.request_password_reset, body.email)


@router.post("/reset-password", status_code=204)
async def reset_password(body: schemas.ResetPasswordRequest, session: DbSession) -> None:
    await service.reset_password(session, body)


@router.post("/change-password", status_code=204)
async def change_password(
    body: schemas.ChangePasswordRequest,
    request: Request,
    user: CurrentUser,
    login: CurrentLogin,
    session: DbSession,
) -> None:
    await service.change_password(session, user, login, body, client_address(request))


@router.get("/me")
async def me(user: CurrentUser, session: DbSession) -> schemas.User:
    return await service.describe_user(session, user)


def client_address(request: Request) -> str:
    return request.client.host if request.client else ""


def set_session_cookie(response: Response, token: str) -> None:
    lifetime = int(SESSION_LIFETIME.total_seconds())
    response.set_cookie(SESSION_COOKIE, token, max_age=lifetime, **cookie_flags())


def cookie_flags() -> dict[str, object]:
    secure = get_settings().app_url.startswith("https")
    return {"httponly": True, "samesite": "lax", "secure": secure}
