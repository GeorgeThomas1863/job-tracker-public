import argparse
import os
import shutil
import socket
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIRECTORY = PROJECT_ROOT / ".claude" / ".tmp" / "pgdata"
OWNER_MARKER = DATA_DIRECTORY / "job-scraper-test-server.pid"
PORT = 5433


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage this project's throwaway Postgres")
    parser.add_argument("command", choices=("start", "stop"))
    command = parser.parse_args().command
    if command == "start":
        start()
    else:
        stop()


def start() -> None:
    if _port_is_open():
        print(f"Postgres port {PORT} is already up; leaving the server untouched")
        return
    binaries = _find_binaries()
    _initialize_database(binaries)
    _run(
        binaries / "pg_ctl.exe",
        "start",
        "-D",
        str(DATA_DIRECTORY),
        "-l",
        str(DATA_DIRECTORY.parent / "postgres.log"),
        "-o",
        f"-h 127.0.0.1 -p {PORT}",
        "-w",
        "-t",
        "30",
    )
    OWNER_MARKER.write_text(_server_pid(), encoding="utf-8")


def stop() -> None:
    if not OWNER_MARKER.exists():
        print("No server started by this project; leaving any existing server untouched")
        return
    binaries = _find_binaries()
    status = subprocess.run(
        [str(binaries / "pg_ctl.exe"), "status", "-D", str(DATA_DIRECTORY)],
        capture_output=True,
        text=True,
        check=False,
    )
    if status.returncode == 3:
        print("This project's test Postgres is already stopped")
        return
    if status.returncode != 0:
        raise RuntimeError(f"Cannot verify test Postgres status: {status.stderr or status.stdout}")
    if OWNER_MARKER.read_text(encoding="utf-8") != _server_pid():
        raise RuntimeError(
            "Refusing to stop Postgres: its process does not match this project's marker"
        )
    _run(binaries / "pg_ctl.exe", "stop", "-D", str(DATA_DIRECTORY), "-m", "fast", "-w")
    OWNER_MARKER.unlink()


def _port_is_open() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=1):
            return True
    except (ConnectionRefusedError, TimeoutError):
        return False


def _find_binaries() -> Path:
    installed = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "PostgreSQL/18/bin"
    if (installed / "pg_ctl.exe").is_file():
        return installed
    executable = shutil.which("pg_ctl.exe")
    if executable is None:
        raise RuntimeError("Postgres binaries were not found; install PostgreSQL 18")
    return Path(executable).resolve().parent


def _initialize_database(binaries: Path) -> None:
    if (DATA_DIRECTORY / "PG_VERSION").exists():
        return
    DATA_DIRECTORY.parent.mkdir(parents=True, exist_ok=True)
    _run(
        binaries / "initdb.exe",
        "-D",
        str(DATA_DIRECTORY),
        "-U",
        "postgres",
        "--auth=trust",
        "--encoding=UTF8",
        "--no-locale",
    )


def _server_pid() -> str:
    return (DATA_DIRECTORY / "postmaster.pid").read_text(encoding="utf-8").splitlines()[0]


def _run(executable: Path, *arguments: str) -> None:
    subprocess.run([str(executable), *arguments], check=True)


if __name__ == "__main__":
    main()
