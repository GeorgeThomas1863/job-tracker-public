from sqlalchemy import delete, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.dml import Delete, Insert

from app.admin.companies import filter_conditions
from app.models import Company, PresetCompany
from app.presets.service import lock_preset
from app.schemas import admin as schemas


async def change_preset_companies(
    session: AsyncSession, preset_id: int, change: schemas.PresetCompaniesChange
) -> None:
    await lock_preset(session, preset_id)
    build = _build_addition if change.on_preset else _build_removal
    await session.execute(build(preset_id, change))
    await session.commit()


def _build_addition(preset_id: int, filters: schemas.CompanyFilters) -> Insert:
    matching = select(literal(preset_id), Company.id).where(*filter_conditions(filters))
    addition = insert(PresetCompany).from_select(["preset_id", "company_id"], matching)
    return addition.on_conflict_do_nothing()


def _build_removal(preset_id: int, filters: schemas.CompanyFilters) -> Delete:
    matching = select(Company.id).where(*filter_conditions(filters))
    return delete(PresetCompany).where(
        PresetCompany.preset_id == preset_id, PresetCompany.company_id.in_(matching)
    )
