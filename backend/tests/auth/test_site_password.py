import time

import httpx
import pytest

from app.auth.login_limits import FAILURE_LIMIT
from app.config import Settings
from app.main import create_app
from app.site_access import tokens
from app.site_access.gate import ACCESS_COOKIE


@pytest.fixture
async def visitor(settings):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()),
        base_url="http://testserver",
        headers={"Origin": settings.app_url},
    ) as client:
        yield client


async def enter(client, password):
    return await client.post("/api/site-access", json={"password": password})


@pytest.mark.parametrize(
    "path", ["/api/auth/me", "/api/jobs", "/api/missing", "/docs", "/openapi.json"]
)
async def test_everything_is_blocked_before_the_site_password(visitor, path):
    response = await visitor.get(path)
    assert response.status_code == 403
    assert response.json() == {"detail": "Site password required"}


async def test_accounts_cannot_be_created_or_used_before_the_site_password(visitor):
    for path in ("/api/auth/signup", "/api/auth/login"):
        assert (await visitor.post(path, json={})).status_code == 403


async def test_an_account_login_does_not_replace_the_site_password(visitor, make_user, login_as):
    await login_as(await make_user(), client=visitor)
    assert (await visitor.get("/api/auth/me")).status_code == 403


async def test_the_right_password_opens_the_site_for_a_day(visitor, settings):
    assert (await visitor.get("/api/site-access")).json() == {"has_access": False}
    response = await enter(visitor, settings.site_password)
    assert response.json() == {"has_access": True}
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "Max-Age=86400" in cookie
    assert (await visitor.get("/api/site-access")).json() == {"has_access": True}
    assert (await visitor.get("/api/auth/me")).status_code == 401


async def test_a_wrong_password_keeps_the_site_closed(visitor):
    response = await enter(visitor, "wrong é")
    assert response.status_code == 401
    assert "set-cookie" not in response.headers
    assert (await visitor.get("/api/site-access")).json() == {"has_access": False}


async def test_guessing_is_stopped_after_too_many_tries(visitor, settings):
    for _ in range(FAILURE_LIMIT):
        assert (await enter(visitor, "wrong")).status_code == 401
    assert (await enter(visitor, settings.site_password)).status_code == 429


async def test_access_ends_after_a_day(visitor, settings, monkeypatch):
    await enter(visitor, settings.site_password)
    later = time.time() + tokens.ACCESS_LIFETIME.total_seconds() + 1
    monkeypatch.setattr(tokens.time, "time", lambda: later)
    assert not tokens.is_valid_access_token(visitor.cookies.get(ACCESS_COOKIE))


@pytest.mark.parametrize("forged", ["", ".", "9999999999", "9999999999.abc", "x.é"])
def test_forged_access_is_refused(forged):
    assert not tokens.is_valid_access_token(forged)


@pytest.mark.parametrize("value", [None, ""])
def test_the_app_will_not_start_without_a_site_password(monkeypatch, value):
    monkeypatch.delenv("PW")
    if value is not None:
        monkeypatch.setenv("PW", value)
    with pytest.raises(ValueError, match="PW"):
        Settings(_env_file=None)
