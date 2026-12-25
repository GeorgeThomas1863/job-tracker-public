"""Turns a board's rows and pages into one listing."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from app.scrapers.base import Board, BoardError, BoardListing, ListedJob
from app.scrapers.text import is_safe_url

# Stops a site that never ends. At ten jobs a page this still covers 20,000 jobs.
MAX_PAGES = 2000
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ListingPage:
    jobs: list[ListedJob]
    total: int | None = None
    # Rows the site counts in its total but gives no usable job for.
    unusable: int = 0
    # What the page held, to recognize a page the site sends twice.
    signature: tuple[str, ...] = ()
    # Whether the site says another page follows. None: it does not say.
    has_next: bool | None = None


PageLoader = Callable[[int], Awaitable[ListingPage]]
JobMerger = Callable[[ListedJob, ListedJob], None]


def build_listing(
    rows: Any, parse_job: Callable[[Any], ListedJob], board: Board, total: int | None = None
) -> BoardListing:
    """The listing of a board that sends all its jobs in one answer."""
    if not isinstance(rows, list):
        raise BoardError(f"{board.platform} {board.board_id}: listing is not a list")
    parsed, _ = split_rows(rows, parse_job, board)
    jobs: dict[str, ListedJob] = {}
    for job in parsed:
        if job.source_id in jobs:
            log_skipped_job(board, job.title, f"duplicate job ID {job.source_id}")
        jobs.setdefault(job.source_id, job)
    every_row_parsed = len(jobs) == len(rows)
    reached_total = total is None or len(jobs) >= total
    return BoardListing(list(jobs.values()), bool(jobs) and every_row_parsed and reached_total)


def build_page(
    rows: list,
    parse_job: Callable[[Any], ListedJob],
    board: Board,
    *,
    total: int | None = None,
    has_next: bool | None = None,
) -> ListingPage:
    jobs, bad_rows = split_rows(rows, parse_job, board)
    signature = [repr(row) for row in bad_rows]
    # Dates are left out: relative ones change between two requests.
    signature += [repr((job.source_id, job.title, job.url, job.location)) for job in jobs]
    return ListingPage(jobs, total, len(bad_rows), tuple(sorted(signature)), has_next)


async def walk_pages(
    load_page: PageLoader,
    board: Board,
    *,
    delay: float = 0,
    merge: JobMerger | None = None,
    every_row_required: bool = False,
) -> BoardListing:
    """The listing of a board that sends its jobs page by page.

    With merge, rows that share a job ID are one job, and the total counts rows.
    With every_row_required, one unusable row leaves the listing incomplete.
    """
    walk = PageWalk(merge, every_row_required)
    name = f"{board.platform} {board.board_id}"
    for number in range(MAX_PAGES):
        if number:
            await asyncio.sleep(delay)
        try:
            page = await load_page(number)
        except BoardError:
            if not walk.found:
                raise
            logger.exception("%s stopped at page %s", name, number + 1)
            return walk.listing(is_complete=False)
        if page.signature in walk.signatures:
            logger.warning("%s repeated a listing page at page %s", name, number + 1)
            return walk.listing(is_complete=False)
        walk.add(page)
        if walk.has_ended(page):
            return walk.listing(is_complete=walk.is_complete(page))
    logger.warning("%s stopped at the limit of %s pages", name, MAX_PAGES)
    return walk.listing(is_complete=False)


@dataclass
class PageWalk:
    """What the pages read so far hold."""

    merge: JobMerger | None
    every_row_required: bool
    found: dict[str, ListedJob] = field(default_factory=dict)
    signatures: set[tuple[str, ...]] = field(default_factory=set)
    total: int | None = None
    rows: int = 0
    unusable: int = 0

    def add(self, page: ListingPage) -> None:
        self.signatures.add(page.signature)
        self.rows += len(page.jobs) + page.unusable
        self.unusable += page.unusable
        if page.total is not None:
            self.total = max(self.total or 0, page.total)
        for job in page.jobs:
            known = self.found.setdefault(job.source_id, job)
            if self.merge and known is not job:
                self.merge(known, job)

    def has_ended(self, page: ListingPage) -> bool:
        if page.has_next is not None:
            return not page.has_next
        return not (page.jobs or page.unusable) or self.has_reached_total()

    def has_reached_total(self) -> bool:
        counted = self.rows if self.merge else len(self.found) + self.unusable
        # A total of 0 beside jobs is wrong, so it proves nothing.
        return bool(self.total) and counted >= self.total

    def is_complete(self, last_page: ListingPage) -> bool:
        if not self.found or (self.every_row_required and self.unusable):
            return False
        if last_page.has_next is None:
            ran_out = self.total is None and not (last_page.jobs or last_page.unusable)
            return ran_out or self.has_reached_total()
        counted = self.rows if self.merge else len(self.found) + self.unusable
        return counted >= max(self.total or 0, self.rows)

    def listing(self, *, is_complete: bool) -> BoardListing:
        return BoardListing(list(self.found.values()), is_complete)


def split_rows(
    rows: list, parse_job: Callable[[Any], ListedJob], board: Board
) -> tuple[list[ListedJob], list]:
    """The jobs the rows give, and the rows that give none."""
    jobs = []
    bad_rows = []
    for row in rows:
        try:
            jobs.append(check_job(parse_job(row)))
        except (ValueError, TypeError, KeyError, IndexError, AttributeError) as error:
            log_skipped_job(board, describe_row(row), error)
            bad_rows.append(row)
    return jobs, bad_rows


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
