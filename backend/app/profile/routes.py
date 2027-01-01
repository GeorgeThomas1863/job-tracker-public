import logging
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, UploadFile

from app.ai.client import AiCallFailed
from app.auth.dependencies import CurrentUser
from app.db import DbSession
from app.profile import service
from app.profile.draft import DraftAlreadyRunning
from app.profile.resume_text import ResumeRejected
from app.schemas.common import Queued
from app.schemas.presets import PresetChoice
from app.schemas.profile import DistanceFields, Profile, ProfileFields, ProfileUpdate

router = APIRouter(prefix="/profile", tags=["profile"])
logger = logging.getLogger(__name__)
DRAFT_FAILED = "The AI could not draft your profile. Try again later."


@router.get("")
async def read_profile(user: CurrentUser, session: DbSession) -> Profile:
    return await service.get_profile(session, user.id)


@router.put("")
async def write_profile(fields: ProfileUpdate, user: CurrentUser, session: DbSession) -> Profile:
    return await service.save_profile(session, user, fields)


@router.put("/distance")
async def write_distance(fields: DistanceFields, user: CurrentUser, session: DbSession) -> Profile:
    return await service.save_distance(session, user, fields)


@router.put("/preset")
async def choose_preset(choice: PresetChoice, user: CurrentUser, session: DbSession) -> Profile:
    return await service.choose_preset(session, user, choice.preset_id)


@router.post("/draft")
async def draft(
    user: CurrentUser,
    session: DbSession,
    file: UploadFile | None = None,
    text: Annotated[str | None, Form()] = None,
) -> ProfileFields:
    try:
        return await service.draft_from_resume(session, user.id, file, text)
    except ResumeRejected as error:
        raise HTTPException(422, str(error)) from error
    except DraftAlreadyRunning as error:
        raise HTTPException(409, str(error)) from error
    except AiCallFailed as error:
        # The provider's reason is about the server's account, so only the log gets it.
        logger.error("Profile draft failed for user %s: %s", user.id, error)
        raise HTTPException(502, DRAFT_FAILED) from error


@router.delete("/resume", status_code=204)
async def remove_resume(user: CurrentUser, session: DbSession) -> None:
    await service.delete_resume(session, user.id)


@router.post("/rescore", status_code=202)
async def rescore(user: CurrentUser, session: DbSession) -> Queued:
    return Queued(queued=await service.rescore_matches(session, user.id))
