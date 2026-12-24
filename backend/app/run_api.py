import argparse

import uvicorn

from app.event_loop import run_async

DEFAULT_PORT = 8000


def main() -> None:
    config = uvicorn.Config("app.main:app", host="127.0.0.1", port=parse_port())
    run_async(uvicorn.Server(config).serve())


def parse_port() -> int:
    parser = argparse.ArgumentParser(description="Run the Job Finder API")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    return parser.parse_args().port


if __name__ == "__main__":
    main()
