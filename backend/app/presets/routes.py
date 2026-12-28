from fastapi import APIRouter

from app.auth.dependencies import CurrentUser
from app.db import DbSession
from app.presets import service
from app.profile.service import get_profile
from app.schemas.common import RecordId
from app.schemas.presets import Preset, PresetUpdate
from app.schemas.profile import Profile

router = APIRouter(prefix="/presets", tags=["presets"])


@router.get("")
async def list_presets(user: CurrentUser, session: DbSession) -> list[Preset]:
    return await service.list_presets(session)


@router.put("/{preset_id}")
async def edit_preset(
    preset_id: RecordId, edit: PresetUpdate, user: CurrentUser, session: DbSession
) -> Profile:
    await service.edit_preset(session, user.id, preset_id, edit)
    return await get_profile(session, user.id)
