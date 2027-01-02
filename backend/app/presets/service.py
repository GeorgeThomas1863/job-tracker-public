from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.presets import Preset as PresetRow
from app.models.presets import PresetCompany
from app.schemas.presets import Preset
from app.schemas.profile import ProfileFields


async def list_presets(session: AsyncSession) -> list[Preset]:
    company_count = (
        select(func.count()).where(PresetCompany.preset_id == PresetRow.id).scalar_subquery()
    )
    rows = await session.execute(select(PresetRow, company_count).order_by(PresetRow.name))
    presets = []
    for row, count in rows:
        fields = ProfileFields.model_validate(row).model_dump()
        presets.append(Preset(id=row.id, name=row.name, company_count=count, **fields))
    return presets


async def require_presets(session: AsyncSession, preset_ids: list[int]) -> list[PresetRow]:
    rows = list(await session.scalars(select(PresetRow).where(PresetRow.id.in_(preset_ids))))
    if len(rows) != len(set(preset_ids)):
        raise HTTPException(404, "Preset not found")
    return rows


async def lock_preset(session: AsyncSession, preset_id: int) -> PresetRow:
    """Makes two changes to one preset's company list run one after the other."""
    row = await session.get(PresetRow, preset_id, with_for_update=True)
    if row is None:
        raise HTTPException(404, "Preset not found")
    return row
