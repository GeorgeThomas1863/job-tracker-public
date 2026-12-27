import asyncio
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from typing import Annotated

import httpx
import pytest
import uvicorn
from fastapi import Depends
from sqlalchemy import select, text

from app import run_api
from app.auth.dependencies import admin_user, current_session, current_user, verified_user
from app.auth.tokens import hash_token
from app.cli import make_admin
from app.config import Settings
from app.db import engine, session_factory
from app.event_loop import create_event_loop
from app.main import create_app
from app.models.auth import Session, User
from app.queue import defer_match, queue_app
from app.tasks import retry_stalled_jobs


async def test_health_is_public(api_client):
    response = await api_client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("origin", [None, "http://attacker.invalid"])
async def test_mutations_require_the_app_origin(api_client, origin):
    headers = {} if origin is None else {"Origin": origin}
    api_client.headers.pop("Origin", None)
    response = await api_client.post("/api/missing", headers=headers)
    assert response.status_code == 403
    assert response.json() == {"detail": "Invalid request origin"}


async def test_matching_origin_reaches_the_route(api_client):
    assert (await api_client.post("/api/missing")).status_code == 404


@pytest.fixture
async def protected_client(site_cookies):
    app = create_app()

    @app.get("/user")
    async def user_route(user: Annotated[User, Depends(current_user)]):
        return {"id": str(user.id)}

    @app.get("/verified")
    async def verified_route(user: Annotated[User, Depends(verified_user)]):
        return {"id": str(user.id)}

    @app.get("/admin")
    async def admin_route(user: Annotated[User, Depends(admin_user)]):
        return {"id": str(user.id)}

    @app.get("/session")
    async def session_route(login: Annotated[Session, Depends(current_session)]):
        return {"user_id": str(login.user_id)}

    @app.get("/number/{value}")
    async def number_route(value: int):
        return value

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
        cookies=site_cookies,
    ) as client:
        yield client


async def test_no_cookie_or_unknown_cookie_is_unauthorized(protected_client):
    assert (await protected_client.get("/user")).status_code == 401
    protected_client.cookies.set("session", "unknown")
    assert (await protected_client.get("/user")).status_code == 401


async def test_cookie_resolves_only_its_hashed_session(make_user, login_as, protected_client):
    user = await make_user()
    token = await login_as(user, client=protected_client)
    assert (await protected_client.get("/user")).json() == {"id": str(user.id)}
    assert (await protected_client.get("/session")).json() == {"user_id": str(user.id)}
    async with session_factory() as session:
        login = await session.scalar(select(Session).where(Session.user_id == user.id))
        assert login.token_hash == hash_token(token)
        assert login.token_hash != token
        await session.delete(login)
        await session.commit()
    assert (await protected_client.get("/user")).status_code == 401


async def test_expired_session_is_unauthorized(make_user, login_as, protected_client):
    user = await make_user()
    await login_as(
        user, client=protected_client, expires_at=datetime.now(UTC) - timedelta(seconds=1)
    )
    assert (await protected_client.get("/user")).status_code == 401


async def test_disabled_user_is_unauthorized(make_user, login_as, protected_client):
    user = await make_user(disabled_at=datetime.now(UTC))
    await login_as(user, client=protected_client)
    assert (await protected_client.get("/user")).status_code == 401


async def test_verification_and_admin_checks(make_user, login_as, protected_client):
    user = await make_user(verified=False)
    await login_as(user, client=protected_client)
    response = await protected_client.get("/verified")
    assert response.status_code == 403
    assert response.json() == {"detail": "Verify your email first"}
    assert (await protected_client.get("/admin")).status_code == 403
    await make_admin(user.email.upper())
    assert (await protected_client.get("/admin")).status_code == 200


async def test_validation_errors_are_one_readable_detail(protected_client):
    response = await protected_client.get("/number/not-a-number")
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert "value" in response.json()["detail"]


def test_settings_normalize_postgres_and_reject_unknown_ai_mode():
    settings = Settings(
        _env_file=None, database_url="postgresql://test/db", anthropic_api_key="test"
    )
    assert settings.database_url == "postgresql+psycopg://test/db"
    with pytest.raises(ValueError):
        Settings(_env_file=None, ai_mode="other")


async def test_tests_use_the_shared_event_loop():
    loop = asyncio.get_running_loop()
    assert isinstance(loop, asyncio.SelectorEventLoop)
    other_loop = create_event_loop()
    assert isinstance(other_loop, asyncio.SelectorEventLoop)
    other_loop.close()


async def test_init_db_is_repeatable():
    for _ in range(2):
        result = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, "-m", "app.cli", "init-db"],
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )
        assert result.returncode == 0, result.stdout + result.stderr
    async with engine.connect() as connection:
        assert await connection.scalar(text("SELECT to_regclass('procrastinate_jobs')"))


async def test_matches_do_not_pile_up_or_overlap(make_user):
    user = await make_user()
    ids = await asyncio.gather(defer_match(user.id), defer_match(user.id), defer_match(user.id))
    assert sum(job_id is not None for job_id in ids) == 1
    async with engine.begin() as connection:
        await connection.execute(text("UPDATE procrastinate_jobs SET status = 'doing'"))
    waiting = await asyncio.gather(defer_match(user.id), defer_match(user.id), defer_match(user.id))
    assert sum(job_id is not None for job_id in waiting) == 1
    async with engine.connect() as connection:
        rows = (
            await connection.execute(
                text("SELECT status, lock, queueing_lock FROM procrastinate_jobs ORDER BY id")
            )
        ).all()
    assert [row.status for row in rows] == ["doing", "todo"]
    assert all(row.lock == row.queueing_lock == f"match:{user.id}" for row in rows)
    assert await queue_app.job_manager.fetch_job(queues=None, worker_id=0) is None


def test_uvicorn_runs_on_the_shared_selector_loop(monkeypatch) -> None:
    observed = []

    class ObservedServer(uvicorn.Server):
        async def startup(self, sockets=None) -> None:
            observed.append(asyncio.get_running_loop())
            self.should_exit = True

    monkeypatch.setattr(run_api.uvicorn, "Server", ObservedServer)
    monkeypatch.setattr(sys, "argv", ["run_api"])
    run_api.main()
    assert len(observed) == 1
    assert isinstance(observed[0], asyncio.SelectorEventLoop)


async def test_stalled_jobs_are_retried_after_a_worker_disappears(make_user) -> None:
    user = await make_user()
    job_id = await defer_match(user.id)
    async with engine.begin() as connection:
        await connection.execute(
            text("UPDATE procrastinate_jobs SET status = 'doing', worker_id = NULL WHERE id = :id"),
            {"id": job_id},
        )
    await retry_stalled_jobs()
    async with engine.connect() as connection:
        status = await connection.scalar(
            text("SELECT status FROM procrastinate_jobs WHERE id = :id"), {"id": job_id}
        )
    assert status == "todo"
    assert queue_app.tasks["app.tasks.match"]


def test_ports_come_from_the_settings_file(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.txt"
    settings_file.write_text("FRONTEND_PORT=5999\nBACKEND_PORT=8999\n", encoding="utf-8")
    for name in ("FRONTEND_PORT", "BACKEND_PORT", "APP_URL"):
        monkeypatch.delenv(name, raising=False)
    settings = Settings(_env_file=settings_file)
    assert settings.backend_port == 8999
    assert settings.app_url == "http://localhost:5999"


@pytest.mark.parametrize("name", ["FRONTEND_PORT", "BACKEND_PORT"])
def test_a_missing_port_is_an_error(name, monkeypatch):
    monkeypatch.delenv(name)
    with pytest.raises(ValueError, match=name.lower()):
        Settings(_env_file=None)
