from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.tokens import hash_token
from app.models.auth import LoginFailure, User
from app.models.base import utc_now

FAILURE_WINDOW = timedelta(minutes=15)
FAILURE_LIMIT = 10


def account_key(user: User | None, identifier: str) -> str:
    # Email and username share one count. Hashing keeps typed text out of the database
    # and fits any length into the index.
    return hash_token(str(user.id) if user else identifier.lower())


async def count_attempt(session: AsyncSession, account: str, address: str) -> None:
    """Record the try as a failure before the password is checked; success clears it.

    Commits, so no lock or connection is held during the slow password check.
    """
    await lock_attempts(session, account, address)
    if await count_recent_failures(session, account, address) >= FAILURE_LIMIT:
        raise HTTPException(429, "Too many attempts. Try again later.")
    session.add(LoginFailure(identifier=account, ip_address=address))
    await session.commit()


async def lock_attempts(session: AsyncSession, account: str, address: str) -> None:
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"login:{account}:{address}"},
    )


async def count_recent_failures(session: AsyncSession, account: str, address: str) -> int:
    return await session.scalar(
        select(func.count())
        .select_from(LoginFailure)
        .where(
            LoginFailure.identifier == account,
            LoginFailure.ip_address == address,
            LoginFailure.created_at > utc_now() - FAILURE_WINDOW,
        )
    )


async def clear_attempts(session: AsyncSession, account: str, address: str) -> None:
    await session.execute(
        delete(LoginFailure).where(
            LoginFailure.identifier == account, LoginFailure.ip_address == address
        )
    )


async def delete_old_failures(session: AsyncSession) -> None:
    cutoff = utc_now() - FAILURE_WINDOW
    await session.execute(delete(LoginFailure).where(LoginFailure.created_at <= cutoff))
