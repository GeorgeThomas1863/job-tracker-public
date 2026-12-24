from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select

from app.auth.tokens import SESSION_COOKIE, hash_token
from app.db import DbSession
from app.models.auth import NOT_DISABLED, Session, User
from app.models.base import utc_now


async def current_session(request: Request, session: DbSession) -> Session:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise not_logged_in()
    result = await session.execute(
        select(Session)
        .join(User, Session.user_id == User.id)
        .where(
            Session.token_hash == hash_token(token),
            Session.expires_at > utc_now(),
            NOT_DISABLED,
        )
    )
    login = result.scalar_one_or_none()
    if login is None:
        raise not_logged_in()
    return login


CurrentLogin = Annotated[Session, Depends(current_session)]


async def current_user(login: CurrentLogin, session: DbSession) -> User:
    user = await session.get(User, login.user_id)
    if user is None:
        raise not_logged_in()
    return user


CurrentUser = Annotated[User, Depends(current_user)]


async def verified_user(user: CurrentUser) -> User:
    if user.verified_at is None:
        raise HTTPException(403, "Verify your email first")
    return user


VerifiedUser = Annotated[User, Depends(verified_user)]


async def admin_user(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(403, "Admin access required")
    return user


def not_logged_in() -> HTTPException:
    return HTTPException(401, "Not logged in")
