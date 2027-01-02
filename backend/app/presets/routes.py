from fastapi import APIRouter

from app.auth.dependencies import CurrentUser
from app.db import DbSession
from app.presets import service
from app.schemas.presets import Preset

router = APIRouter(prefix="/presets", tags=["presets"])


@router.get("")
async def list_presets(user: CurrentUser, session: DbSession) -> list[Preset]:
    return await service.list_presets(session)
