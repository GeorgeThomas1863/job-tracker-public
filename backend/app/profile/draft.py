import logging
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from pydantic import BaseModel

from app.ai.client import ask_structured
from app.config import PROMPTS
from app.enums import AiPurpose, SeniorityLevel
from app.schemas.common import CountInt
from app.schemas.profile import (
    MAX_ENTRIES,
    MAX_ENTRY_LENGTH,
    TEXT_LIST_FIELDS,
    ProfileFields,
    ProfileText,
    clean_list,
)

logger = logging.getLogger(__name__)
# Spend is recorded only after a call, so parallel drafts would all pass the daily limit check.
# Held in memory because one API process runs.
_drafting_users: set[UUID] = set()


class DraftAlreadyRunning(Exception):
    pass


class ResumeDraft(BaseModel):
    """Only what a resume can say. Every field is required so the model leaves unknowns empty."""

    target_titles: list[str]
    title_keywords: list[str]
    skills: list[str]
    preferred_industries: list[str]
    seniority_levels: list[SeniorityLevel]
    years_experience: CountInt | None
    summary: ProfileText | None
    home_location: ProfileText | None


@contextmanager
def single_draft(user_id: UUID) -> Iterator[None]:
    if user_id in _drafting_users:
        raise DraftAlreadyRunning("A draft is already being written. Wait for it to finish.")
    _drafting_users.add(user_id)
    try:
        yield
    finally:
        _drafting_users.discard(user_id)


async def draft_profile(user_id: UUID, resume: str) -> ProfileFields:
    answer = await ask_structured(
        user_id,
        None,
        AiPurpose.profile_draft,
        (PROMPTS / "profile_draft.md").read_text(encoding="utf-8"),
        f"<resume>\n{resume}\n</resume>",
        ResumeDraft,
    )
    return _to_fields(answer)


def _to_fields(draft: ResumeDraft) -> ProfileFields:
    values = draft.model_dump()
    for name in TEXT_LIST_FIELDS:
        if name in values:
            values[name] = _fit_list(name, values[name])
    return ProfileFields(**values)


def _fit_list(name: str, values: list[str]) -> list[str]:
    entries = clean_list(values)
    fitting = [entry for entry in entries if len(entry) <= MAX_ENTRY_LENGTH][:MAX_ENTRIES]
    if len(fitting) < len(entries):
        logger.warning(
            "Dropped %d over-limit draft entries from %s", len(entries) - len(fitting), name
        )
    return fitting
