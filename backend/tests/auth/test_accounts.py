import asyncio
import re
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import pytest
from builders import add_profile
from sqlalchemy import func, select, text, update

from app.auth import email, passwords
from app.auth.tokens import hash_token
from app.db import session_factory
from app.enums import EmailTokenPurpose
from app.main import create_app
from app.models.auth import EmailToken, LoginFailure, Session, User

PASSWORD = "correct-password"
NEW_PASSWORD = "different-password"
LINK_PATHS = {"verify": "/api/auth/verify", "reset": "/api/auth/reset-password"}


@pytest.fixture
def mailbox(monkeypatch):
    messages = []

    async def capture(recipient: str, subject: str, path: str) -> None:
        messages.append((recipient, subject, path.split("token=")[1]))

    monkeypatch.setattr(email, "send_email", capture)
    return messages


@pytest.fixture
async def other_client(settings, site_cookies):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()),
        base_url="http://testserver",
        headers={"Origin": settings.app_url},
        cookies=site_cookies,
    ) as client:
        yield client


async def signup(client, **changes):
    body = {"email": "Person@example.com", "username": "Person", "password": PASSWORD}
    return await client.post("/api/auth/signup", json=body | changes)


async def sign_in(client, identifier="Person", password=PASSWORD):
    return await client.post(
        "/api/auth/login", json={"identifier": identifier, "password": password}
    )


async def forgot(client, address="Person@example.com"):
    return await client.post("/api/auth/forgot-password", json={"email": address})


async def end_cooldown():
    async with session_factory() as session:
        earlier = datetime.now(UTC) - timedelta(minutes=2)
        await session.execute(update(EmailToken).values(created_at=earlier))
        await session.commit()


async def use_link(client, purpose, token):
    body = {"token": token, "password": NEW_PASSWORD}
    return await client.post(LINK_PATHS[purpose], json=body)


async def signup_with_link(client, mailbox, purpose):
    await signup(client)
    if purpose == "reset":
        await forgot(client)
    return mailbox[-1][2]


def printed_token(capsys, page):
    pattern = rf"^http://localhost:5173/{page}\?token=([\w-]+)$"
    return re.search(pattern, capsys.readouterr().out, re.MULTILINE).group(1)


async def test_signup_prints_a_working_link_and_the_username_logs_in(api_client, capsys):
    response = await signup(api_client)
    assert response.status_code == 201
    assert response.json()["is_verified"] is False
    assert response.json()["has_confirmed_profile"] is False
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Max-Age=2592000" in cookie
    assert "Secure" not in cookie
    token = printed_token(capsys, "verify")
    assert (await use_link(api_client, "verify", token)).status_code == 204
    reply = await sign_in(api_client, "PERSON")
    assert reply.status_code == 200
    assert reply.json()["is_verified"] is True
    assert reply.json()["has_confirmed_profile"] is False


async def test_email_logs_in_and_logout_ends_the_old_cookie(api_client, make_user):
    await make_user(email="Person@example.com")
    assert (await sign_in(api_client, "PERSON@EXAMPLE.COM")).status_code == 200
    old_cookie = api_client.cookies.get("session")
    assert (await api_client.post("/api/auth/logout")).status_code == 204
    api_client.cookies.set("session", old_cookie)
    assert (await api_client.get("/api/auth/me")).status_code == 401


@pytest.mark.parametrize("change", [{"email": "PERSON@EXAMPLE.COM"}, {"username": "pERSON"}])
async def test_signup_rejects_a_duplicate_in_another_letter_case(api_client, mailbox, change):
    assert (await signup(api_client)).status_code == 201
    second = {"email": "other@example.com", "username": "Other"} | change
    assert (await signup(api_client, **second)).status_code == 409


async def test_parallel_signups_create_one_account(api_client, mailbox):
    replies = await asyncio.gather(signup(api_client), signup(api_client))
    assert sorted(reply.status_code for reply in replies) == [201, 409]
    assert len(mailbox) == 1


async def test_database_holds_no_plain_password_or_token(api_client, mailbox):
    await signup(api_client)
    verify_token = mailbox[-1][2]
    await forgot(api_client)
    reset_token = mailbox[-1][2]
    session_token = api_client.cookies.get("session")
    await sign_in(api_client, "typed-by-mistake", PASSWORD)
    async with session_factory() as session:
        stored = []
        for table in ("users", "sessions", "email_tokens", "login_failures"):
            rows = await session.execute(text(f"SELECT CAST(t AS text) FROM {table} t"))
            stored.extend(rows.scalars())
        user = await session.scalar(select(User))
    dump = "\n".join(stored)
    for secret in (PASSWORD, session_token, verify_token, reset_token, "typed-by-mistake"):
        assert secret not in dump
    assert hash_token(session_token) in dump
    assert hash_token(verify_token) in dump
    assert await passwords.verify_password(PASSWORD, user.password_hash)
    assert len(reset_token) >= 43


@pytest.mark.parametrize(
    "purpose,lifetime", [("verify", timedelta(hours=24)), ("reset", timedelta(hours=1))]
)
async def test_links_expire_on_time(api_client, mailbox, purpose, lifetime):
    token = await signup_with_link(api_client, mailbox, purpose)
    matches = EmailToken.token_hash == hash_token(token)
    async with session_factory() as session:
        link = await session.scalar(select(EmailToken).where(matches))
        assert lifetime - timedelta(minutes=1) < link.expires_at - datetime.now(UTC) <= lifetime
        link.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        await session.commit()
    assert (await use_link(api_client, purpose, token)).status_code == 400


@pytest.mark.parametrize("purpose", ["verify", "reset"])
async def test_a_new_link_makes_the_earlier_one_useless(api_client, mailbox, purpose):
    old = await signup_with_link(api_client, mailbox, purpose)
    await end_cooldown()
    if purpose == "verify":
        await api_client.post("/api/auth/resend-verification")
    else:
        await forgot(api_client)
    assert (await use_link(api_client, purpose, old)).status_code == 400
    assert (await use_link(api_client, purpose, mailbox[-1][2])).status_code == 204


async def test_parallel_reset_requests_leave_one_working_link(api_client, mailbox):
    await signup(api_client)
    await asyncio.gather(forgot(api_client), forgot(api_client), forgot(api_client))
    assert len(mailbox) == 2
    assert (await use_link(api_client, "reset", mailbox[-1][2])).status_code == 204


@pytest.mark.parametrize("purpose", ["verify", "reset"])
async def test_only_one_of_two_parallel_requests_can_use_a_link(api_client, mailbox, purpose):
    token = await signup_with_link(api_client, mailbox, purpose)
    replies = await asyncio.gather(
        use_link(api_client, purpose, token), use_link(api_client, purpose, token)
    )
    assert sorted(reply.status_code for reply in replies) == [204, 400]


async def test_reset_changes_the_password_once_and_ends_every_session(api_client, mailbox):
    token = await signup_with_link(api_client, mailbox, "reset")
    old_cookie = api_client.cookies.get("session")
    assert (await use_link(api_client, "reset", token)).status_code == 204
    assert (await use_link(api_client, "reset", token)).status_code == 400
    api_client.cookies.set("session", old_cookie)
    assert (await api_client.get("/api/auth/me")).status_code == 401
    assert (await sign_in(api_client)).status_code == 401
    assert (await sign_in(api_client, password=NEW_PASSWORD)).status_code == 200


async def test_eleventh_parallel_try_is_blocked_across_email_and_username(api_client, make_user):
    await make_user(username="Person", email="Person@example.com")
    replies = await asyncio.gather(
        *(
            sign_in(api_client, "PERSON" if number % 2 else "PERSON@example.com", "wrong")
            for number in range(11)
        )
    )
    assert sorted(reply.status_code for reply in replies) == [401] * 10 + [429]
    assert (await sign_in(api_client)).status_code == 429


async def test_success_clears_the_failure_count(api_client, make_user):
    await make_user(username="Person")
    for _ in range(9):
        await sign_in(api_client, password="wrong")
    assert (await sign_in(api_client)).status_code == 200
    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(LoginFailure)) == 0


async def test_login_deletes_expired_records(api_client, make_user):
    user = await make_user(username="Person")
    old = datetime.now(UTC) - timedelta(days=31)
    async with session_factory() as session:
        session.add(Session(user_id=user.id, token_hash="expired", expires_at=old))
        session.add(
            EmailToken(
                user_id=user.id,
                token_hash="expired",
                expires_at=old,
                purpose=EmailTokenPurpose.verify,
            )
        )
        session.add(LoginFailure(identifier="old", ip_address="old", created_at=old))
        await session.commit()
    assert (await sign_in(api_client)).status_code == 200
    async with session_factory() as session:
        assert await session.scalar(select(LoginFailure)) is None
        assert await session.scalar(select(EmailToken)) is None
        assert await session.scalar(select(Session).where(Session.token_hash == "expired")) is None


async def test_a_huge_login_name_gets_the_normal_login_error(api_client):
    reply = await sign_in(api_client, "x" * 20_000)
    assert reply.status_code == 401
    assert reply.json() == {"detail": "Invalid login"}


async def test_disabled_and_unknown_accounts_look_the_same(api_client, make_user, monkeypatch):
    await make_user(username="Person", disabled_at=datetime.now(UTC))
    checked = []
    original = passwords.verify_password

    async def observe(password, password_hash):
        checked.append(password_hash)
        return await original(password, password_hash)

    monkeypatch.setattr(passwords, "verify_password", observe)
    disabled = await sign_in(api_client)
    unknown = await sign_in(api_client, "unknown")
    assert disabled.status_code == unknown.status_code == 401
    assert disabled.json() == unknown.json()
    assert len(checked) == 2


async def test_disabled_user_gets_no_reset_link_and_cannot_use_one(api_client, mailbox):
    token = await signup_with_link(api_client, mailbox, "reset")
    async with session_factory() as session:
        await session.execute(update(User).values(disabled_at=datetime.now(UTC)))
        await session.commit()
    assert (await use_link(api_client, "reset", token)).status_code == 400
    sent = len(mailbox)
    assert (await forgot(api_client)).status_code == 204
    assert len(mailbox) == sent


async def test_a_reset_during_login_leaves_no_session_for_the_old_password(
    api_client, make_user, monkeypatch
):
    await make_user(username="Person")
    original = passwords.verify_password

    async def verify_then_reset(password, password_hash):
        matches = await original(password, password_hash)
        async with session_factory() as session:
            await session.execute(update(User).values(password_hash="replaced"))
            await session.commit()
        return matches

    monkeypatch.setattr(passwords, "verify_password", verify_then_reset)
    assert (await sign_in(api_client)).status_code == 401
    async with session_factory() as session:
        assert await session.scalar(select(Session)) is None


async def test_a_second_email_within_a_minute_is_not_sent(api_client, mailbox):
    await signup(api_client)
    assert (await api_client.post("/api/auth/resend-verification")).status_code == 429
    await forgot(api_client)
    assert (await forgot(api_client)).status_code == 204
    assert len(mailbox) == 2


async def test_guessing_the_current_password_is_limited(api_client, make_user, login_as):
    await login_as(await make_user())
    body = {"current_password": "wrong", "new_password": NEW_PASSWORD}
    for _ in range(10):
        await api_client.post("/api/auth/change-password", json=body)
    body["current_password"] = PASSWORD
    assert (await api_client.post("/api/auth/change-password", json=body)).status_code == 429


async def test_a_password_change_cancels_an_unused_reset_link(api_client, mailbox):
    token = await signup_with_link(api_client, mailbox, "reset")
    body = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert (await api_client.post("/api/auth/change-password", json=body)).status_code == 204
    assert (await use_link(api_client, "reset", token)).status_code == 400


async def test_password_change_keeps_this_session_and_ends_the_others(
    api_client, other_client, make_user, login_as
):
    user = await make_user()
    await login_as(user)
    await login_as(user, client=other_client)
    wrong = {"current_password": "wrong", "new_password": NEW_PASSWORD}
    assert (await api_client.post("/api/auth/change-password", json=wrong)).status_code == 400
    right = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert (await api_client.post("/api/auth/change-password", json=right)).status_code == 204
    assert (await api_client.get("/api/auth/me")).status_code == 200
    assert (await other_client.get("/api/auth/me")).status_code == 401
    assert (await sign_in(api_client, user.username, NEW_PASSWORD)).status_code == 200


async def test_verifying_starts_matching_for_a_confirmed_profile(api_client, mailbox, db_session):
    user_id = UUID((await signup(api_client)).json()["id"])
    await add_profile(user_id)
    assert (await use_link(api_client, "verify", mailbox[-1][2])).status_code == 204
    assert (await api_client.get("/api/auth/me")).json()["has_confirmed_profile"] is True
    assert await db_session.scalar(text("SELECT count(*) FROM procrastinate_jobs")) == 1


async def test_forgot_password_answers_before_any_email_is_sent(
    settings, site_cookies, make_user, monkeypatch
):
    await make_user(email="real@example.com")
    events = []

    async def record_email(recipient, subject, path):
        events.append("email")

    monkeypatch.setattr(email, "send_email", record_email)
    application = create_app()

    async def recorded_app(scope, receive, send):
        async def record_send(message):
            if message["type"] == "http.response.body" and not message.get("more_body"):
                events.append("response")
            await send(message)

        await application(scope, receive, record_send)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=recorded_app),
        base_url="http://testserver",
        headers={"Origin": settings.app_url},
        cookies=site_cookies,
    ) as client:
        assert (await forgot(client, "real@example.com")).status_code == 204
        assert (await forgot(client, "unknown@example.com")).status_code == 204
    assert events == ["response", "email", "response"]


async def test_smtp_host_sends_through_smtp(settings, monkeypatch):
    sent = []

    async def record_send(message, **options):
        sent.append((message, options))

    monkeypatch.setattr(email.aiosmtplib, "send", record_send)
    monkeypatch.setattr(settings, "smtp_host", "mail.example.com")
    await email.send_password_reset("person@example.com", "abc")
    message, options = sent[0]
    assert message["To"] == "person@example.com"
    assert "/reset-password?token=abc" in message.get_content()
    assert options["hostname"] == "mail.example.com"
    assert options["start_tls"] is True


async def test_https_cookie_is_secure(api_client, mailbox, settings, monkeypatch):
    monkeypatch.setattr(settings, "app_url", "https://example.com")
    api_client.headers["Origin"] = settings.app_url
    response = await signup(api_client)
    assert "Secure" in response.headers["set-cookie"]
