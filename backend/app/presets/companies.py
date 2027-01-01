"""Which companies a preset covers. One with no companies listed covers them all."""

import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import Select, delete, func, insert, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models import Company, Preset, PresetCompany, Profile

logger = logging.getLogger(__name__)


def listed_companies(preset_id: int | None) -> Select:
    return select(PresetCompany.company_id).where(PresetCompany.preset_id == preset_id)


def covers_company(preset_id: int | None, company_id: ColumnElement) -> ColumnElement:
    """True for every company when there is no preset or its list is empty."""
    listed = listed_companies(preset_id)
    return or_(~listed.exists(), company_id.in_(listed))


async def has_company_list(session: AsyncSession, preset_id: int | None) -> bool:
    return await session.scalar(select(listed_companies(preset_id).exists()))


async def find_limiting_preset(session: AsyncSession, user_id: UUID) -> int | None:
    """The user's preset, if it has a company list. None means every company is covered."""
    return await session.scalar(
        select(Profile.preset_id).where(
            Profile.user_id == user_id,
            Profile.preset_id.in_(select(PresetCompany.preset_id)),
        )
    )


async def set_preset_companies(session: AsyncSession, preset_name: str, path: Path) -> int:
    """Replaces a preset's list with the companies named in a file, one name per line."""
    preset_id = await session.scalar(select(Preset.id).where(Preset.name == preset_name))
    if preset_id is None:
        raise ValueError(f"No preset named {preset_name}")
    company_ids = await _find_companies(session, _read_names(path))
    # An empty list would silently widen the preset to every company.
    if not company_ids:
        raise ValueError(f"No company named in {path} is in the database")
    await session.execute(delete(PresetCompany).where(PresetCompany.preset_id == preset_id))
    rows = [{"preset_id": preset_id, "company_id": company_id} for company_id in company_ids]
    await session.execute(insert(PresetCompany), rows)
    return len(rows)


def _read_names(path: Path) -> list[str]:
    """Skips blank lines and lines that start with #."""
    names = []
    for line in path.read_text(encoding="utf-8").splitlines():
        name = line.strip()
        if name and not name.startswith("#"):
            names.append(name)
    return names


async def _find_companies(session: AsyncSession, names: list[str]) -> set[int]:
    company_ids = set()
    for name in names:
        found = await session.scalars(
            select(Company.id).where(func.lower(Company.name) == name.lower())
        )
        matching = found.all()
        if not matching:
            logger.warning("SKIPPED COMPANY %s: not in the database", name)
        company_ids.update(matching)
    return company_ids
