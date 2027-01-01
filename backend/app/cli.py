import argparse
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from sqlalchemy import select

from app.admin.companies import test_board
from app.admin.company_import import import_companies
from app.config import get_settings
from app.db import engine, session_factory
from app.enums import Platform
from app.event_loop import run_async
from app.matching.check import check_ai
from app.models.auth import User, email_matches
from app.places.load import load_places
from app.presets.companies import set_preset_companies
from app.presets.starters import add_starter_presets
from app.queue import queue_app
from app.scrapers.base import Board

BACKEND = Path(__file__).resolve().parents[1]
QUEUE_SCHEMA_LOCK = 84237913


def main() -> None:
    arguments = parse_arguments()
    if arguments.command == "init-db":
        init_db()
    else:
        run_async(dispatch_command(arguments))


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Job Finder administration")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-db")
    commands.add_parser("make-admin").add_argument("email")
    commands.add_parser("import-companies").add_argument("path", type=Path)
    commands.add_parser("load-places")
    preset = commands.add_parser("set-preset-companies")
    preset.add_argument("preset")
    preset.add_argument("path", type=Path)
    board = commands.add_parser("check-board")
    board.add_argument("platform", choices=list(Platform))
    board.add_argument("board_id")
    board.add_argument("--host")
    commands.add_parser("check-ai")
    return parser.parse_args()


def init_db() -> None:
    command.upgrade(migration_config(), "head")
    run_async(init_queue_schema())
    run_async(init_presets())


def migration_config() -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    return config


async def init_queue_schema() -> None:
    url = get_settings().postgres_dsn
    async with await psycopg.AsyncConnection.connect(url, autocommit=True) as connection:
        await connection.execute("SELECT pg_advisory_lock(%s)", [QUEUE_SCHEMA_LOCK])
        result = await connection.execute("SELECT to_regclass('public.procrastinate_jobs')")
        if (await result.fetchone())[0] is None:
            async with queue_app.open_async():
                await queue_app.schema_manager.apply_schema_async()
        await connection.execute("SELECT pg_advisory_unlock(%s)", [QUEUE_SCHEMA_LOCK])


async def init_presets() -> None:
    try:
        async with session_factory() as session:
            await add_starter_presets(session)
    finally:
        await engine.dispose()


async def dispatch_command(arguments: argparse.Namespace) -> None:
    try:
        await execute_command(arguments)
    finally:
        await engine.dispose()


async def execute_command(arguments: argparse.Namespace) -> None:
    await COMMANDS[arguments.command](arguments)


async def make_admin_command(arguments: argparse.Namespace) -> None:
    await make_admin(arguments.email)


async def import_companies_command(arguments: argparse.Namespace) -> None:
    async with session_factory() as session:
        print(await import_companies(session, arguments.path))
        await session.commit()


async def load_places_command(arguments: argparse.Namespace) -> None:
    async with session_factory() as session:
        places = await load_places(session)
        await session.commit()
    print(f"Loaded {len(places.zip_codes)} zip codes and {len(places.towns)} towns")


async def set_preset_companies_command(arguments: argparse.Namespace) -> None:
    async with session_factory() as session:
        print(await set_preset_companies(session, arguments.preset, arguments.path))
        await session.commit()


async def check_board_command(arguments: argparse.Namespace) -> None:
    result = await test_board(
        Board(Platform(arguments.platform), arguments.board_id, arguments.host)
    )
    print(result.model_dump_json())


async def check_ai_command(arguments: argparse.Namespace) -> None:
    await check_ai()


async def make_admin(email: str) -> None:
    async with session_factory() as session:
        user = await session.scalar(select(User).where(email_matches(email)))
        if user is None:
            raise ValueError(f"No user with email {email}")
        user.is_admin = True
        await session.commit()


COMMANDS = {
    "make-admin": make_admin_command,
    "import-companies": import_companies_command,
    "load-places": load_places_command,
    "set-preset-companies": set_preset_companies_command,
    "check-board": check_board_command,
    "check-ai": check_ai_command,
}


if __name__ == "__main__":
    main()
