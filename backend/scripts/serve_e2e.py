import argparse
import os
import subprocess
import sys
from pathlib import Path

import psycopg
from psycopg import sql

BACKEND = Path(__file__).resolve().parents[1]
WORK_DIRECTORY = BACKEND.parent / ".claude" / ".tmp"
SETTINGS_FILE = WORK_DIRECTORY / "e2e-settings.txt"
API_LOG = WORK_DIRECTORY / "e2e-api.log"
SERVER_URL = "postgresql://postgres@localhost:5433"
DATABASE_NAME = "job_finder_e2e"


def main() -> None:
    arguments = parse_arguments()
    if arguments.drop:
        drop_database()
    else:
        serve(arguments.port, arguments.app_url)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the API on a throwaway demo database")
    parser.add_argument("--port", type=int, default=8010)
    parser.add_argument("--app-url", default="http://localhost:5183")
    parser.add_argument("--drop", action="store_true", help="only drop the demo database")
    return parser.parse_args()


def serve(port: int, app_url: str) -> None:
    environment = write_settings(app_url)
    create_database()
    try:
        prepare_database(environment)
        run_api(environment, port)
    finally:
        drop_database()


def write_settings(app_url: str) -> dict[str, str]:
    values = {
        "DATABASE_URL": f"{SERVER_URL}/{DATABASE_NAME}",
        "ANTHROPIC_API_KEY": "not-a-key",
        "AI_MODE": "fake",
        "APP_URL": app_url,
        "SMTP_HOST": "",
        "USER_DAILY_AI_LIMIT_USD": "1.00",
    }
    WORK_DIRECTORY.mkdir(parents=True, exist_ok=True)
    lines = [f"{name}={value}\n" for name, value in values.items()]
    SETTINGS_FILE.write_text("".join(lines), encoding="utf-8")
    # Shell variables beat the settings file, so the same values are set there too.
    return os.environ | values | {"APP_ENV_FILE": str(SETTINGS_FILE)}


def create_database() -> None:
    drop_database()
    run_on_server("CREATE DATABASE {}")


def drop_database() -> None:
    run_on_server("DROP DATABASE IF EXISTS {} WITH (FORCE)")


def run_on_server(statement: str) -> None:
    with psycopg.connect(f"{SERVER_URL}/postgres", autocommit=True) as connection:
        connection.execute(sql.SQL(statement).format(sql.Identifier(DATABASE_NAME)))


def prepare_database(environment: dict[str, str]) -> None:
    for arguments in (["-m", "app.cli", "init-db"], [str(BACKEND / "scripts" / "seed_demo.py")]):
        subprocess.run([sys.executable, *arguments], env=environment, check=True)


def run_api(environment: dict[str, str], port: int) -> None:
    command = [sys.executable, "-m", "app.run_api", "--port", str(port)]
    with API_LOG.open("w", encoding="utf-8") as log:
        subprocess.run(command, env=environment, stdout=log, stderr=subprocess.STDOUT, check=True)


if __name__ == "__main__":
    main()
