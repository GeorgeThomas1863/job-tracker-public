from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from app.enums import Platform
from app.scrapers.http import HttpClient


@dataclass(frozen=True, slots=True)
class Board:
    platform: Platform
    board_id: str
    host: str | None = None


@dataclass(slots=True)
class ListedJob:
    source_id: str
    url: str
    title: str
    department: str | None = None
    location: str | None = None
    country_codes: list[str] = field(default_factory=list)
    is_remote: bool | None = None
    salary: str | None = None
    posted_at: datetime | None = None
    description: str | None = None
    # A title of "" is not known yet. A guessed one was read from the job's link.
    is_title_guessed: bool = False


@dataclass(slots=True)
class BoardListing:
    jobs: list[ListedJob] = field(default_factory=list)
    is_complete: bool = False


@dataclass(slots=True)
class JobPosting:
    description: str | None
    posted_at: datetime | None = None
    location: str | None = None
    salary: str | None = None
    title: str | None = None


class BoardError(Exception):
    pass


class JobGone(BoardError):
    pass


class Fetcher(Protocol):
    description_in_listing: bool

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing: ...

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting: ...


class ListingFetcher:
    description_in_listing = True

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        raise NotImplementedError(f"{board.platform} includes descriptions in its listing")
