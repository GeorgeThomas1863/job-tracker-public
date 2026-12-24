import logging
from uuid import UUID

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import email, login_limits, passwords, tokens
from app.db import session_factory
from app.enums import EmailTokenPurpose
from app.models.auth import Session, User, email_matches
from app.models.base import utc_now
from app.models.profile import CONFIRMED_PROFILE, Profile
from app.queue import defer_match
from app.schemas import auth as schemas

logger = logging.getLogger(__name__)


async def signup(
    session: AsyncSession, body: schemas.SignupRequest, tasks: BackgroundTasks
) -> tuple[schemas.User, str]:
    user = await add_user(session, body)
    link_token = await tokens.issue_link(session, user.id, EmailTokenPurpose.verify)
    session_token = await tokens.create_session(session, user.id)
    await session.commit()
    # Sent after the response: a mail failure must not fail an account that already exists.
    tasks.add_task(email.send_verification, user.email, link_token)
    return await describe_user(session, user), session_token


async def add_user(session: AsyncSession, body: schemas.SignupRequest) -> User:
    password_hash = await passwords.hash_password(body.password)
    user = User(email=body.email, username=body.username, password_hash=password_hash)
    session.add(user)
    try:
        await session.flush()
    except IntegrityError as error:
        raise HTTPException(409, "Email or username already in use") from error
    return user


async def verify(session: AsyncSession, link_token: str) -> None:
    user = await tokens.consume_link(session, link_token, EmailTokenPurpose.verify)
    user.verified_at = user.verified_at or utc_now()
    await session.commit()
    # Read after the commit, so a profile confirmed at the same moment is not missed.
    if await has_confirmed_profile(session, user.id):
        await defer_match(user.id)


async def resend_verification(session: AsyncSession, user: User) -> None:
    if user.verified_at is not None:
        return
    if await tokens.was_link_just_issued(session, user.id, EmailTokenPurpose.verify):
        raise HTTPException(429, "Wait a minute before asking for another email")
    link_token = await tokens.issue_link(session, user.id, EmailTokenPurpose.verify)
    await session.commit()
    await email.send_verification(user.email, link_token)


async def login(
    session: AsyncSession, body: schemas.LoginRequest, address: str
) -> tuple[schemas.User, str]:
    user = await find_account(session, body.identifier)
    account = login_limits.account_key(user, body.identifier)
    await delete_expired_records(session)
    await login_limits.count_attempt(session, account, address)
    await check_credentials(user, body.password)
    await login_limits.clear_attempts(session, account, address)
    session_token = await start_session(session, user)
    await session.commit()
    return await describe_user(session, user), session_token


async def find_account(session: AsyncSession, identifier: str) -> User | None:
    is_username = func.lower(User.username) == func.lower(identifier)
    return await session.scalar(select(User).where(or_(email_matches(identifier), is_username)))


async def delete_expired_records(session: AsyncSession) -> None:
    await tokens.delete_expired(session)
    await login_limits.delete_old_failures(session)
    await session.commit()


async def check_credentials(user: User | None, password: str) -> None:
    matches = await passwords.verify_password(password, user.password_hash if user else None)
    if user is None or not matches or user.disabled_at is not None:
        raise invalid_login()


async def start_session(session: AsyncSession, user: User) -> str:
    checked_hash = user.password_hash
    current = await tokens.lock_user(session, user.id)
    # A reset or disable may have landed while the password was being checked.
    if current.password_hash != checked_hash or current.disabled_at is not None:
        raise invalid_login()
    return await tokens.create_session(session, user.id)


def invalid_login() -> HTTPException:
    return HTTPException(401, "Invalid login")


async def logout(session: AsyncSession, session_token: str | None) -> None:
    if session_token:
        await tokens.delete_session(session, session_token)
        await session.commit()


async def request_password_reset(email_address: str) -> None:
    async with session_factory() as session:
        user = await session.scalar(select(User).where(email_matches(email_address)))
        if user is None:
            return
        if user.disabled_at is not None:
            logger.info("Skipped password reset for disabled user %s", user.id)
            return
        if await tokens.was_link_just_issued(session, user.id, EmailTokenPurpose.reset):
            logger.info("Skipped repeat password reset for user %s", user.id)
            return
        link_token = await tokens.issue_link(session, user.id, EmailTokenPurpose.reset)
        await session.commit()
    await email.send_password_reset(user.email, link_token)


async def reset_password(session: AsyncSession, body: schemas.ResetPasswordRequest) -> None:
    user = await tokens.consume_link(session, body.token, EmailTokenPurpose.reset)
    user.password_hash = await passwords.hash_password(body.password)
    await tokens.delete_user_sessions(session, user.id)
    await session.commit()


async def change_password(
    session: AsyncSession,
    user: User,
    login: Session,
    body: schemas.ChangePasswordRequest,
    address: str,
) -> None:
    account = login_limits.account_key(user, user.username)
    await login_limits.count_attempt(session, account, address)
    user = await tokens.lock_user(session, user.id)
    if not await passwords.verify_password(body.current_password, user.password_hash):
        # Not 401: the user is still logged in.
        raise HTTPException(400, "Current password is incorrect")
    await login_limits.clear_attempts(session, account, address)
    user.password_hash = await passwords.hash_password(body.new_password)
    await tokens.delete_user_sessions(session, user.id, keep_id=login.id)
    await tokens.delete_links(session, user.id, EmailTokenPurpose.reset)
    await session.commit()


async def describe_user(session: AsyncSession, user: User) -> schemas.User:
    return schemas.User(
        id=user.id,
        email=user.email,
        username=user.username,
        is_verified=user.verified_at is not None,
        is_admin=user.is_admin,
        has_confirmed_profile=await has_confirmed_profile(session, user.id),
    )


async def has_confirmed_profile(session: AsyncSession, user_id: UUID) -> bool:
    confirmed = select(Profile.user_id).where(Profile.user_id == user_id, CONFIRMED_PROFILE)
    return await session.scalar(confirmed) is not None
