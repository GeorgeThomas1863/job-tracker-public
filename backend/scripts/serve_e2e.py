import argparse
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from psycopg import sql

BACKEND = Path(__file__).resolve().parents[1]
WORK_DIRECTORY = BACKEND.parent / ".claude" / ".tmp"
SERVER_URL = "postgresql://postgres@localhost:5433"
SITE_PASSWORD = "demo-site-password"
DEFAULT_PORTS = {"http": 80, "https": 443}


def main() -> None:
    arguments = parse_arguments()
    if arguments.drop:
        drop_database(arguments.port)
    else:
        serve(arguments.port, arguments.app_url)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the API on a throwaway demo database")
    parser.add_argument("--port", type=int, default=8010)
    parser.add_argument("--app-url", default="http://localhost:5183")
    parser.add_argument("--drop", action="store_true", help="only drop that port's database")
    return parser.parse_args()


def serve(port: int, app_url: str) -> None:
    environment = write_settings(port, app_url)
    create_database(port)
    try:
        prepare_database(environment)
        run_api(environment, port)
    finally:
        drop_database(port)


def write_settings(port: int, app_url: str) -> dict[str, str]:
    values = {
        "DATABASE_URL": f"{SERVER_URL}/{build_database_name(port)}",
        "ANTHROPIC_API_KEY": "not-a-key",
        "PW": SITE_PASSWORD,
        "AI_MODE": "fake",
        "APP_URL": app_url,
        "FRONTEND_PORT": str(read_url_port(app_url)),
        "BACKEND_PORT": str(port),
        "SMTP_HOST": "",
        "USER_DAILY_AI_LIMIT_USD": "1.00",
    }
    settings_file = WORK_DIRECTORY / f"e2e-settings-{port}.txt"
    WORK_DIRECTORY.mkdir(parents=True, exist_ok=True)
    lines = [f"{name}={value}\n" for name, value in values.items()]
    settings_file.write_text("".join(lines), encoding="utf-8")
    # Shell variables beat the settings file, so the same values are set there too.
    return os.environ | values | {"APP_ENV_FILE": str(settings_file)}


def read_url_port(url: str) -> int:
    parts = urlsplit(url)
    return parts.port or DEFAULT_PORTS[parts.scheme]


def create_database(port: int) -> None:
    drop_database(port)
    run_on_server("CREATE DATABASE {}", port)


def drop_database(port: int) -> None:
    run_on_server("DROP DATABASE IF EXISTS {} WITH (FORCE)", port)


def run_on_server(statement: str, port: int) -> None:
    with psycopg.connect(f"{SERVER_URL}/postgres", autocommit=True) as connection:
        connection.execute(sql.SQL(statement).format(sql.Identifier(build_database_name(port))))


# Servers on different ports can run at once, so each has its own database.
def build_database_name(port: int) -> str:
    return f"job_finder_e2e_{port}"


def prepare_database(environment: dict[str, str]) -> None:
    for arguments in (["-m", "app.cli", "init-db"], [str(BACKEND / "scripts" / "seed_demo.py")]):
        subprocess.run([sys.executable, *arguments], env=environment, check=True)


def run_api(environment: dict[str, str], port: int) -> None:
    command = [sys.executable, "-m", "app.run_api", "--port", str(port)]
    api_log = WORK_DIRECTORY / f"e2e-api-{port}.log"
    with api_log.open("w", encoding="utf-8") as log:
        subprocess.run(command, env=environment, stdout=log, stderr=subprocess.STDOUT, check=True)


if __name__ == "__main__":
    main()
