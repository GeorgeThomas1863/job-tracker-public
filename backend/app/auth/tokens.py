import hashlib
import secrets
from datetime import timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import EmailTokenPurpose
from app.models.auth import EmailToken, Session, User
from app.models.base import utc_now

SESSION_COOKIE = "session"
TOKEN_BYTES = 32
SESSION_LIFETIME = timedelta(days=30)
LINK_COOLDOWN = timedelta(minutes=1)
LINK_LIFETIMES = {
    EmailTokenPurpose.verify: timedelta(hours=24),
    EmailTokenPurpose.reset: timedelta(hours=1),
}


async def create_session(session: AsyncSession, user_id: UUID) -> str:
    token = new_token()
    expires_at = utc_now() + SESSION_LIFETIME
    session.add(Session(user_id=user_id, token_hash=hash_token(token), expires_at=expires_at))
    return token


async def delete_session(session: AsyncSession, token: str) -> None:
    await session.execute(delete(Session).where(Session.token_hash == hash_token(token)))


async def delete_user_sessions(
    session: AsyncSession, user_id: UUID, keep_id: int | None = None
) -> None:
    statement = delete(Session).where(Session.user_id == user_id)
    if keep_id is not None:
        statement = statement.where(Session.id != keep_id)
    await session.execute(statement)


async def issue_link(session: AsyncSession, user_id: UUID, purpose: EmailTokenPurpose) -> str:
    # The lock makes parallel requests take turns, so only the newest link survives.
    await lock_user(session, user_id)
    await delete_links(session, user_id, purpose)
    token = new_token()
    expires_at = utc_now() + LINK_LIFETIMES[purpose]
    session.add(
        EmailToken(
            user_id=user_id, purpose=purpose, token_hash=hash_token(token), expires_at=expires_at
        )
    )
    return token


async def was_link_just_issued(
    session: AsyncSession, user_id: UUID, purpose: EmailTokenPurpose
) -> bool:
    # Locked until the caller commits, so parallel requests cannot all pass.
    await lock_user(session, user_id)
    recent = select(EmailToken.id).where(
        EmailToken.user_id == user_id,
        EmailToken.purpose == purpose,
        EmailToken.created_at > utc_now() - LINK_COOLDOWN,
    )
    return await session.scalar(recent) is not None


async def delete_links(session: AsyncSession, user_id: UUID, purpose: EmailTokenPurpose) -> None:
    await session.execute(
        delete(EmailToken).where(EmailToken.user_id == user_id, EmailToken.purpose == purpose)
    )


async def consume_link(session: AsyncSession, token: str, purpose: EmailTokenPurpose) -> User:
    matches = (EmailToken.token_hash == hash_token(token), EmailToken.purpose == purpose)
    user_id = await session.scalar(select(EmailToken.user_id).where(*matches))
    if user_id is None:
        raise invalid_link()
    # User first, then link: the same lock order as issue_link, so the two cannot deadlock.
    user = await lock_user(session, user_id)
    now = utc_now()
    used = await session.scalar(
        update(EmailToken)
        .where(*matches, EmailToken.used_at.is_(None), EmailToken.expires_at > now)
        .values(used_at=now)
        .returning(EmailToken.id)
    )
    if used is None or user.disabled_at is not None:
        raise invalid_link()
    return user


def invalid_link() -> HTTPException:
    return HTTPException(400, "Invalid or expired link")


async def lock_user(session: AsyncSession, user_id: UUID) -> User:
    statement = select(User).where(User.id == user_id).with_for_update()
    return await session.scalar(statement.execution_options(populate_existing=True))


async def delete_expired(session: AsyncSession) -> None:
    now = utc_now()
    await session.execute(delete(Session).where(Session.expires_at <= now))
    await session.execute(delete(EmailToken).where(EmailToken.expires_at <= now))


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
