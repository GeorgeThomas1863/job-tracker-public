from uuid import UUID

from fastapi import UploadFile
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.matching.records import queued_values
from app.models.auth import User
from app.models.base import utc_now
from app.models.jobs import IS_OPEN, Job
from app.models.matching import NOT_HIDDEN, UserJob
from app.models.profile import Profile as ProfileRow
from app.presets.service import lock_preset
from app.profile.draft import draft_profile, single_draft
from app.profile.resume_text import read_resume
from app.queue import defer_match
from app.schemas.profile import Profile, ProfileFields, ProfileUpdate


async def get_profile(session: AsyncSession, user_id: UUID) -> Profile:
    row = await session.get(ProfileRow, user_id)
    return Profile() if row is None else _to_profile(row)


async def save_profile(session: AsyncSession, user: User, fields: ProfileUpdate) -> Profile:
    row = await _lock_profile(session, user.id)
    is_first_confirmation = row.confirmed_at is None
    _confirm_fields(row, fields, preset_id=None)
    await session.commit()
    if is_first_confirmation and user.verified_at is not None:
        await defer_match(user.id)
    return _to_profile(row)


async def choose_preset(session: AsyncSession, user: User, preset_id: int) -> Profile:
    preset = await lock_preset(session, preset_id)
    row = await _lock_profile(session, user.id)
    _confirm_fields(row, ProfileFields.model_validate(preset), preset_id)
    await session.commit()
    if user.verified_at is not None:
        await defer_match(user.id)
    return _to_profile(row)


async def draft_from_resume(
    session: AsyncSession, user_id: UUID, file: UploadFile | None, text: str | None
) -> ProfileFields:
    with single_draft(user_id):
        # Ends the login check's transaction, so no connection is held during the AI call.
        await session.commit()
        resume = await read_resume(file, text)
        fields = await draft_profile(user_id, resume)
        row = await _lock_profile(session, user_id)
        row.resume_text = resume
        await session.commit()
    return fields


async def delete_resume(session: AsyncSession, user_id: UUID) -> None:
    await session.execute(
        update(ProfileRow).where(ProfileRow.user_id == user_id).values(resume_text=None)
    )
    await session.commit()


async def rescore_matches(session: AsyncSession, user_id: UUID) -> int:
    queued = await _queue_open_matches(session, user_id)
    await session.commit()
    await defer_match(user_id)
    return queued


async def _lock_profile(session: AsyncSession, user_id: UUID) -> ProfileRow:
    await session.execute(insert(ProfileRow).values(user_id=user_id).on_conflict_do_nothing())
    return await session.get_one(ProfileRow, user_id, with_for_update=True)


def _confirm_fields(row: ProfileRow, fields: ProfileFields, preset_id: int | None) -> None:
    for name, value in fields.model_dump(mode="json").items():
        setattr(row, name, value)
    row.preset_id = preset_id
    row.version += 1
    row.confirmed_at = row.confirmed_at or utc_now()


async def _queue_open_matches(session: AsyncSession, user_id: UUID) -> int:
    version = select(ProfileRow.version).where(ProfileRow.user_id == user_id).scalar_subquery()
    result = await session.execute(
        update(UserJob)
        .where(
            UserJob.user_id == user_id,
            NOT_HIDDEN,
            UserJob.status.is_(None),
            UserJob.job_id.in_(select(Job.id).where(IS_OPEN)),
        )
        .values(**queued_values(version))
    )
    return result.rowcount


def _to_profile(row: ProfileRow) -> Profile:
    profile = Profile.model_validate(row)
    profile.has_resume = row.resume_text is not None
    return profile
