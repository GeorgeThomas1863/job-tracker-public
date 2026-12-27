import secrets

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import login_limits
from app.config import get_settings
from app.site_access.tokens import create_access_token

# Shares the login failure table, where every other key is a hash.
ATTEMPTS_KEY = "site-password"


async def grant_access(session: AsyncSession, password: str, address: str) -> str:
    await login_limits.count_attempt(session, ATTEMPTS_KEY, address)
    check_password(password)
    await login_limits.clear_attempts(session, ATTEMPTS_KEY, address)
    await session.commit()
    return create_access_token()


def check_password(password: str) -> None:
    if not secrets.compare_digest(password.encode(), get_settings().site_password.encode()):
        raise HTTPException(401, "Wrong site password")
