from app.event_loop import run_async
from app.limits import MAX_TASKS_AT_ONCE
from app.queue import queue_app


def main() -> None:
    run_async(run_worker())


async def run_worker() -> None:
    async with queue_app.open_async():
        await queue_app.run_worker_async(
            concurrency=MAX_TASKS_AT_ONCE, install_signal_handlers=False
        )


if __name__ == "__main__":
    main()
