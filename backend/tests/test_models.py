import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import engine
from app.enums import Platform, RunStatus, RunTrigger
from app.models import Base, Company, Profile, ScrapeRun, User


async def test_migration_matches_every_application_model() -> None:
    async with engine.connect() as connection:
        differences = await connection.run_sync(find_model_differences)
    assert differences == []


async def test_company_identity_treats_missing_hosts_as_equal(db_session: AsyncSession) -> None:
    db_session.add(Company(name="First", platform=Platform.ashby, board_id="example"))
    await db_session.commit()
    db_session.add(Company(name="Duplicate", platform=Platform.ashby, board_id="example"))
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


@pytest.mark.parametrize("field", ["email", "username"])
async def test_account_identity_is_unique_ignoring_case(
    field: str,
    db_session: AsyncSession,
) -> None:
    db_session.add(User(email="First@example.com", username="FirstUser", password_hash="hash"))
    await db_session.commit()
    values = {"email": "second@example.com", "username": "SecondUser", "password_hash": "hash"}
    values[field] = "FIRST@EXAMPLE.COM" if field == "email" else "FIRSTUSER"
    db_session.add(User(**values))
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


@pytest.mark.parametrize("status", [RunStatus.queued, RunStatus.running, RunStatus.stopping])
async def test_only_one_scrape_can_be_active(
    status: RunStatus,
    db_session: AsyncSession,
) -> None:
    db_session.add(ScrapeRun(trigger=RunTrigger.manual, status=RunStatus.running))
    await db_session.commit()
    db_session.add(ScrapeRun(trigger=RunTrigger.schedule, status=status))
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


async def test_finished_scrapes_do_not_block_a_new_run(db_session: AsyncSession) -> None:
    db_session.add(ScrapeRun(trigger=RunTrigger.manual, status=RunStatus.finished))
    db_session.add(ScrapeRun(trigger=RunTrigger.schedule, status=RunStatus.queued))
    await db_session.commit()


async def test_profile_rejects_unknown_seniority_values(db_session: AsyncSession) -> None:
    user = User(email="profile@example.com", username="profile", password_hash="hash")
    db_session.add(user)
    await db_session.flush()
    db_session.add(Profile(user_id=user.id, seniority_levels=["invented"]))
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


def find_model_differences(connection: Connection) -> list[object]:
    context = MigrationContext.configure(
        connection, opts={"include_name": include_application_table}
    )
    return compare_metadata(context, Base.metadata)


def include_application_table(name: str | None, kind: str, parent_names: dict[str, str]) -> bool:
    return kind != "table" or name in Base.metadata.tables
