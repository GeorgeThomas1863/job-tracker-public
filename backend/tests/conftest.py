import asyncio
import os
import secrets
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import httpx
import psycopg
import pytest
from alembic import command
from psycopg import sql
from pwdlib import PasswordHash
from sqlalchemy import text

DATABASE_NAME = f"test_jobs_{uuid4().hex}"
DATABASE_URL = f"postgresql+psycopg://postgres@localhost:5433/{DATABASE_NAME}"
ADMIN_URL = "postgresql://postgres@localhost:5433/postgres"

os.environ.update(
    {
        "APP_ENV_FILE": "",
        "DATABASE_URL": DATABASE_URL,
        "ANTHROPIC_API_KEY": "test-not-a-key",
        "PW": "test-site-password",
        "AI_MODE": "fake",
        "FRONTEND_PORT": "5173",
        "BACKEND_PORT": "8000",
    }
)

from app.auth.tokens import hash_token
from app.cli import init_queue_schema, migration_config
from app.config import Settings, get_settings
from app.db import engine, session_factory
from app.event_loop import create_event_loop
from app.main import create_app
from app.models import Base
from app.models.auth import Session, User
from app.queue import queue_app
from app.scrapers import registry
from app.site_access.gate import ACCESS_COOKIE
from app.site_access.tokens import create_access_token


def pytest_configure(config: pytest.Config) -> None:
    get_settings.cache_clear()


def pytest_asyncio_loop_factories() -> dict[str, Callable[[], asyncio.AbstractEventLoop]]:
    return {"shared": create_event_loop}


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    if asyncio.iscoroutinefunction(metafunc.function):
        return
    # pytest-asyncio only applies the loop-factory hook to coroutine tests.
    metafunc.fixturenames.append("_asyncio_loop_factory")
    metafunc.parametrize(
        "_asyncio_loop_factory",
        [create_event_loop],
        indirect=True,
        scope="session",
        ids=[pytest.HIDDEN_PARAM],
    )


@pytest.fixture(scope="session")
def settings() -> Settings:
    return get_settings()


@pytest.fixture(scope="session", autouse=True)
async def database(settings: Settings) -> AsyncIterator[None]:
    async with await psycopg.AsyncConnection.connect(ADMIN_URL, autocommit=True) as connection:
        await connection.execute(
            sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DATABASE_NAME))
        )
    try:
        await asyncio.to_thread(command.upgrade, migration_config(), "head")
        await init_queue_schema()
        await queue_app.open_async()
        yield
    finally:
        await queue_app.close_async()
        await engine.dispose()
        async with await psycopg.AsyncConnection.connect(ADMIN_URL, autocommit=True) as connection:
            await connection.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(DATABASE_NAME))
            )


@pytest.fixture(autouse=True)
async def clean_database(database: None) -> AsyncIterator[None]:
    yield
    names = [f'"{table.name}"' for table in Base.metadata.sorted_tables]
    names.append('"procrastinate_jobs"')
    async with engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {', '.join(names)} RESTART IDENTITY CASCADE"))


@pytest.fixture
async def db_session(database: None) -> AsyncIterator:
    async with session_factory() as session:
        yield session


@pytest.fixture
def site_cookies() -> dict[str, str]:
    return {ACCESS_COOKIE: create_access_token()}


@pytest.fixture
async def api_client(
    settings: Settings, site_cookies: dict[str, str]
) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
        headers={"Origin": settings.app_url},
        cookies=site_cookies,
    ) as client:
        yield client


@pytest.fixture
def use_fetcher(monkeypatch: pytest.MonkeyPatch) -> Callable:
    def replace_every_platform(fake: object) -> None:
        monkeypatch.setattr(registry, "import_module", lambda name: SimpleNamespace(fetcher=fake))

    return replace_every_platform


@pytest.fixture
def make_user() -> Callable:
    return create_user


async def create_user(
    *,
    email: str | None = None,
    username: str | None = None,
    password: str = "correct-password",
    verified: bool = True,
    is_admin: bool = False,
    **values: object,
):
    suffix = uuid4().hex[:12]
    user = User(
        email=email or f"user-{suffix}@example.com",
        username=username or f"user-{suffix}",
        password_hash=PasswordHash.recommended().hash(password),
        verified_at=datetime.now(UTC) if verified else None,
        is_admin=is_admin,
        **values,
    )
    async with session_factory() as session:
        session.add(user)
        await session.commit()
    return user


@pytest.fixture
def login_as(api_client: httpx.AsyncClient) -> Callable:
    async def create_login(user, *, client=None, expires_at=None) -> str:
        token = secrets.token_urlsafe(32)
        login = Session(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=expires_at or datetime.now(UTC) + timedelta(days=30),
        )
        async with session_factory() as session:
            session.add(login)
            await session.commit()
        (client or api_client).cookies.set("session", token)
        return token

    return create_login
