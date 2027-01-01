import logging
import re
from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.enums import Platform
from app.failures import describe_failure
from app.models import Company, ScrapeRunBoard
from app.pages import fetch_page
from app.places.area import require_known_zip
from app.presets.companies import listed_companies
from app.presets.service import require_presets
from app.schemas import admin as schemas
from app.schemas.common import Page
from app.scrapers.base import Board
from app.scrapers.closing import is_complete_listing
from app.scrapers.http import HttpClient
from app.scrapers.registry import get_fetcher
from app.scrapers.store import board_of
from app.scrapers.text import is_safe_url

SAMPLE_TITLE_COUNT = 5
# Their board ID is the careers site's own address.
ADDRESS_PLATFORMS = (Platform.successfactors, Platform.avature, Platform.sitemap)
HOST_NAME = re.compile(r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}")
PRIVATE_SUFFIXES = (".localhost", ".local", ".internal")
logger = logging.getLogger(__name__)


async def list_companies(
    session: AsyncSession, query: schemas.CompanyQuery
) -> Page[schemas.Company]:
    conditions = filter_conditions(query)
    if query.preset_id is not None:
        is_listed = Company.id.in_(listed_companies(query.preset_id))
        conditions.append(is_listed if query.on_preset else ~is_listed)
    matching = select(Company).where(*conditions)
    rows, total = await fetch_page(session, matching, query.page, Company.name, Company.id)
    companies = [company for (company,) in rows]
    latest = await _latest_results(session, companies)
    items = [_company_response(company, latest.get(company.id)) for company in companies]
    return Page(items=items, total=total, page=query.page)


async def create_company(session: AsyncSession, data: schemas.CompanyCreate) -> schemas.Company:
    company = Company(**data.model_dump(exclude={"preset_ids"}))
    company.presets = await require_presets(session, data.preset_ids)
    await _save_company(session, company)
    return _company_response(company, None)


async def edit_company(
    session: AsyncSession, company_id: int, data: schemas.CompanyPatch
) -> schemas.Company:
    company = await _require_company(session, company_id)
    # Before the other edits: this reads the database, which would write them outside the 409 below.
    if data.preset_ids is not None:
        company.presets = await require_presets(session, data.preset_ids)
    for field, value in data.model_dump(exclude_unset=True, exclude={"preset_ids"}).items():
        setattr(company, field, value)
    await _save_company(session, company)
    latest = await _latest_results(session, [company])
    return _company_response(company, latest.get(company.id))


async def test_company(session: AsyncSession, company_id: int) -> schemas.CompanyTestResult:
    board = board_of(await _require_company(session, company_id))
    # Listing a board can take minutes, so the connection goes back to the pool first.
    await session.close()
    return await test_board(board)


async def test_board(board: Board) -> schemas.CompanyTestResult:
    try:
        async with HttpClient() as http:
            listing = await get_fetcher(board.platform).list_jobs(board, http)
    except Exception as error:
        logger.exception("Test of %s board %s failed", board.platform, board.board_id)
        return schemas.CompanyTestResult(
            jobs_found=0,
            is_complete=False,
            sample_titles=[],
            error=describe_failure("Board test", error),
        )
    return schemas.CompanyTestResult(
        jobs_found=len(listing.jobs),
        is_complete=is_complete_listing(listing),
        sample_titles=[job.title for job in listing.jobs[:SAMPLE_TITLE_COUNT]],
        error=None,
    )


def validate_company(company: Company) -> None:
    if company.host is not None:
        _validate_host(_host_name(company))
    if company.careers_url and not is_safe_url(company.careers_url):
        raise ValueError("careers_url must be an http or https address")
    if company.platform in ADDRESS_PLATFORMS:
        _validate_board_address(company.board_id)


def _host_name(company: Company) -> str:
    # Taleo Business Edition runs in numbered zones: phe.tbe.taleo.net/phe02.
    if company.platform == Platform.taleobe:
        return re.sub(r"/[a-z0-9]+$", "", company.host)
    return company.host


def filter_conditions(filters: schemas.CompanyFilters) -> list[ColumnElement]:
    conditions = []
    if filters.search:
        conditions.append(Company.name.icontains(filters.search, autoescape=True))
    if filters.platform:
        conditions.append(Company.platform == filters.platform)
    if filters.is_active is not None:
        conditions.append(Company.is_active == filters.is_active)
    return conditions


async def _require_company(session: AsyncSession, company_id: int) -> Company:
    company = await session.get(Company, company_id)
    if company is None:
        raise HTTPException(404, "Company not found")
    return company


async def _save_company(session: AsyncSession, company: Company) -> None:
    try:
        validate_company(company)
        if company.home_zip is not None:
            # The edits must not be written yet, or a repeated board would fail outside the 409 below.
            with session.no_autoflush:
                await require_known_zip(session, company.home_zip)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    session.add(company)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(409, "Company already exists") from error


async def _latest_results(
    session: AsyncSession, companies: list[Company]
) -> dict[int, ScrapeRunBoard]:
    results = await session.scalars(
        select(ScrapeRunBoard)
        .where(ScrapeRunBoard.company_id.in_([company.id for company in companies]))
        .ext(distinct_on(ScrapeRunBoard.company_id))
        .order_by(
            ScrapeRunBoard.company_id,
            ScrapeRunBoard.finished_at.desc(),
            ScrapeRunBoard.id.desc(),
        )
    )
    return {result.company_id: result for result in results}


def _company_response(company: Company, latest: ScrapeRunBoard | None) -> schemas.Company:
    return schemas.Company(
        id=company.id,
        name=company.name,
        platform=company.platform,
        board_id=company.board_id,
        host=company.host,
        careers_url=company.careers_url,
        home_zip=company.home_zip,
        is_active=company.is_active,
        preset_ids=[preset.id for preset in company.presets],
        last_run=board_response(latest, company.name) if latest else None,
    )


def board_response(result: ScrapeRunBoard, company_name: str) -> schemas.BoardResult:
    return schemas.BoardResult(
        company_id=result.company_id,
        company_name=company_name,
        status=result.status,
        jobs_found=result.jobs_found,
        jobs_new=result.jobs_new,
        jobs_closed=result.jobs_closed,
        duration_ms=result.duration_ms,
        error=result.error,
        finished_at=result.finished_at,
    )


def _validate_host(host: str) -> None:
    is_name = len(host) <= 253 and HOST_NAME.fullmatch(host)
    if not is_name or host.lower().endswith(PRIVATE_SUFFIXES):
        raise ValueError("host must be a plain public host name")


def _validate_board_address(address: str) -> None:
    message = "board_id must be a public https address"
    try:
        parts = urlsplit(address)
        if parts.scheme != "https" or parts.username or parts.password or parts.port:
            raise ValueError(message)
        _validate_host(parts.hostname or "")
    except ValueError as error:
        raise ValueError(message) from error
