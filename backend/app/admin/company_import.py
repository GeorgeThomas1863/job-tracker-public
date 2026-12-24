import json
import logging
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.companies import validate_company
from app.enums import Platform
from app.models import Company
from app.scrapers.text import is_safe_url

logger = logging.getLogger(__name__)


async def import_companies(session: AsyncSession, path: str | Path) -> int:
    imported = set()
    for entry in _read_entries(path):
        if entry.get("notWorking") is True or entry.get("ats") not in Platform:
            continue
        try:
            company = _build_company(entry)
        except ValueError as error:
            logger.warning("SKIPPED COMPANY %s: %s", entry.get("name"), error)
            continue
        board = (company.platform, company.board_id, company.host)
        # A bought company can point at its owner's board. The owner is listed first.
        if board in imported:
            logger.info("SKIPPED COMPANY %s: its board is already listed", company.name)
            continue
        await _upsert_company(session, company)
        imported.add(board)
    return len(imported)


def _read_entries(path: str | Path) -> list[dict]:
    entries = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        raise ValueError(f"Company file {path} must hold a JSON list of objects")
    return entries


def _build_company(entry: dict) -> Company:
    company = Company(
        name=_require_text(entry, "name"),
        platform=Platform(entry["ats"]),
        board_id=_require_text(entry, "slug"),
        host=entry.get("host") or None,
        careers_url=_read_careers_url(entry),
    )
    validate_company(company)
    return company


def _require_text(entry: dict, field: str) -> str:
    value = entry.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} is missing")
    return value.strip()


def _read_careers_url(entry: dict) -> str | None:
    url = entry.get("humanUrl") or None
    if url and not is_safe_url(url):
        logger.warning("DROPPED CAREERS LINK of %s: not http or https", entry.get("name"))
        return None
    return url


async def _upsert_company(session: AsyncSession, company: Company) -> None:
    statement = insert(Company).values(
        name=company.name,
        platform=company.platform,
        board_id=company.board_id,
        host=company.host,
        careers_url=company.careers_url,
    )
    await session.execute(
        statement.on_conflict_do_update(
            index_elements=[Company.platform, Company.board_id, Company.host],
            set_={"name": company.name, "careers_url": company.careers_url},
        )
    )
