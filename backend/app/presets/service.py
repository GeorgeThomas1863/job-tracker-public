from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.presets import Preset as PresetRow
from app.models.profile import Profile as ProfileRow
from app.schemas.presets import Preset, PresetUpdate

PRESET_CHANGED = (
    "This preset changed after you opened it. Reload the page, then make your changes again."
)


async def list_presets(session: AsyncSession) -> list[Preset]:
    rows = await session.scalars(select(PresetRow).order_by(PresetRow.name))
    return [Preset.model_validate(row) for row in rows]


async def edit_preset(
    session: AsyncSession, user_id: UUID, preset_id: int, edit: PresetUpdate
) -> None:
    row = await lock_preset(session, preset_id)
    await _require_latest(session, user_id, preset_id, edit.profile_version)
    values = edit.model_dump(mode="json", exclude={"profile_version"})
    for name, value in values.items():
        setattr(row, name, value)
    # Matching reads each user's profile, so the edit goes to everyone on the preset at once.
    await session.execute(
        update(ProfileRow)
        .where(ProfileRow.preset_id == preset_id)
        .values(**values, version=ProfileRow.version + 1)
    )
    await session.commit()


async def lock_preset(session: AsyncSession, preset_id: int) -> PresetRow:
    """Holds off edits, so a user joining the preset during one never keeps the old values."""
    row = await session.get(PresetRow, preset_id, with_for_update=True)
    if row is None:
        raise HTTPException(404, "Preset not found")
    return row


async def _require_latest(
    session: AsyncSession, user_id: UUID, preset_id: int, version: int
) -> None:
    """Every edit of a preset raises the version of each profile on it."""
    latest = await session.scalar(
        select(ProfileRow.version).where(
            ProfileRow.user_id == user_id, ProfileRow.preset_id == preset_id
        )
    )
    if latest != version:
        raise HTTPException(409, PRESET_CHANGED)
