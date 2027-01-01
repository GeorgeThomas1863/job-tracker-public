import inspect
from collections.abc import Callable

import pytest
from builders import add_company

from app.db import session_factory
from app.enums import Platform, RunTrigger
from app.models import Company, ScrapeRun
from app.scrapers.base import Board, BoardListing, JobPosting, ListedJob
from app.scrapers.runner import run_scrape


class FakeFetcher:
    """Answers each board with the listing, failure or coroutine set for its board ID."""

    def __init__(self) -> None:
        self.description_in_listing = True
        self.listings: dict[str, BoardListing | Exception | Callable] = {}
        self.listed: list[str] = []
        self.posting: Callable | None = None

    async def list_jobs(self, board: Board, http: object) -> BoardListing:
        self.listed.append(board.board_id)
        answer = self.listings[board.board_id]
        if isinstance(answer, Exception):
            raise answer
        if inspect.iscoroutinefunction(answer):
            return await answer()
        return answer

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: object
    ) -> JobPosting:
        return await self.posting()


@pytest.fixture
def fetcher(use_fetcher: Callable) -> FakeFetcher:
    fake = FakeFetcher()
    use_fetcher(fake)
    return fake


@pytest.fixture
def make_listing() -> Callable:
    def build(*source_ids: str, is_complete: bool = True, **values: object) -> BoardListing:
        jobs = []
        for source_id in source_ids:
            fields = {"title": f"Job {source_id}", **values}
            url = f"https://example.com/jobs/{source_id}"
            jobs.append(ListedJob(source_id=source_id, url=url, **fields))
        return BoardListing(jobs=jobs, is_complete=is_complete)

    return build


@pytest.fixture
def make_company() -> Callable:
    async def create(board_id: str, platform: Platform = Platform.greenhouse) -> Company:
        return await add_company(board_id, name=board_id.title(), platform=platform)

    return create


@pytest.fixture
def scrape() -> Callable:
    async def run_new_scrape(preset_id: int | None = None) -> ScrapeRun:
        async with session_factory() as session:
            run = ScrapeRun(trigger=RunTrigger.manual, preset_id=preset_id)
            session.add(run)
            await session.commit()
            run_id = run.id
        await run_scrape(run_id)
        async with session_factory() as session:
            return await session.get(ScrapeRun, run_id)

    return run_new_scrape
