"""Turns a board's rows and pages into one listing."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from itertools import count
from typing import Any

from app.scrapers.base import Board, BoardError, BoardListing, ListedJob
from app.scrapers.text import is_safe_url

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ListingPage:
    jobs: list[ListedJob]
    total: int | None = None
    # Rows the site counts in its total but gives no usable job for.
    unusable: int = 0


PageLoader = Callable[[int], Awaitable[ListingPage]]


def build_listing(
    rows: Any, parse_job: Callable[[Any], ListedJob], board: Board, total: int | None = None
) -> BoardListing:
    """The listing of a board that sends all its jobs in one answer."""
    if not isinstance(rows, list):
        raise BoardError(f"{board.platform} {board.board_id}: listing is not a list")
    jobs: dict[str, ListedJob] = {}
    for job in parse_rows(rows, parse_job, board):
        if job.source_id in jobs:
            log_skipped_job(board, job.title, f"duplicate job ID {job.source_id}")
        jobs.setdefault(job.source_id, job)
    every_row_parsed = len(jobs) == len(rows)
    reached_total = total is None or len(jobs) >= total
    return BoardListing(list(jobs.values()), bool(jobs) and every_row_parsed and reached_total)


async def walk_pages(load_page: PageLoader, *, delay: float = 0) -> BoardListing:
    """The listing of a board that sends its jobs page by page."""
    found: dict[str, ListedJob] = {}
    total: int | None = None
    unusable = 0
    for number in count():
        if number:
            await asyncio.sleep(delay)
        try:
            page = await load_page(number)
        except BoardError:
            if not found:
                raise
            logger.exception("Listing stopped at page %s with %s jobs", number + 1, len(found))
            return BoardListing(list(found.values()), is_complete=False)
        if page.total is not None:
            total = max(total or 0, page.total)
        known = len(found)
        for job in page.jobs:
            found.setdefault(job.source_id, job)
        unusable += page.unusable
        reached_total = total is not None and len(found) + unusable >= total
        if reached_total or len(found) == known:
            ran_out = total is None and not page.jobs
            is_complete = bool(found) and (reached_total or ran_out)
            return BoardListing(list(found.values()), is_complete)


def parse_rows(rows: list, parse_job: Callable[[Any], ListedJob], board: Board) -> list[ListedJob]:
    jobs = []
    for row in rows:
        try:
            jobs.append(check_job(parse_job(row)))
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            log_skipped_job(board, describe_row(row), error)
    return jobs


def check_job(job: ListedJob) -> ListedJob:
    if not job.title:
        raise ValueError("missing title")
    if not is_safe_url(job.url):
        raise ValueError(f"unsafe job link {job.url!r}")
    return job


def log_skipped_job(board: Board, job: object, reason: object) -> None:
    logger.warning("Skipped %s %s job %s: %s", board.platform, board.board_id, job, reason)


def describe_row(row: Any) -> Any:
    fields = row.get("data", row) if isinstance(row, dict) else None
    if not isinstance(fields, dict):
        return repr(row)
    name = fields.get("title") or fields.get("text") or fields.get("name") or fields.get("id")
    return name or repr(row)


def read_object(data: Any, board: Board) -> dict:
    if not isinstance(data, dict):
        raise BoardError(f"{board.platform} {board.board_id}: answer is not a JSON object")
    return data


def read_rows(data: Any, key: str, board: Board) -> list:
    rows = read_object(data, board).get(key)
    if not isinstance(rows, list):
        raise BoardError(f"{board.platform} {board.board_id}: missing {key} list")
    return rows


def read_total(data: dict, key: str, board: Board) -> int | None:
    total = data.get(key)
    if total is not None and not isinstance(total, int):
        raise BoardError(f"{board.platform} {board.board_id}: invalid total {total!r}")
    return total
