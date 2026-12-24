import logging
from uuid import UUID

from pydantic import BaseModel, field_validator

from app.ai.client import ask_structured
from app.enums import AiPurpose
from app.matching.prompt_text import job_text, system_prompt
from app.matching.scoring import MAX_POINTS, points_field
from app.models.jobs import Job
from app.models.profile import Profile

MAX_FLAGS = 5
logger = logging.getLogger(__name__)


class GradeAnswer(BaseModel):
    """Every field is required, so the model has to say null for what it cannot judge."""

    role_fit: int = points_field("role_fit")
    salary: int | None = points_field("salary")
    company: int | None = points_field("company")
    location: int | None = points_field("location")
    seniority: int | None = points_field("seniority")
    green_flags: list[str]
    red_flags: list[str]
    summary: str

    # Extra flags are cut, not rejected: a retry would cost money for no better grade.
    @field_validator("green_flags", "red_flags")
    @classmethod
    def keep_first_flags(cls, flags: list[str]) -> list[str]:
        if len(flags) > MAX_FLAGS:
            logger.warning("Dropped %d flags over the limit", len(flags) - MAX_FLAGS)
        return flags[:MAX_FLAGS]


async def grade_job(
    user_id: UUID, job_id: int | None, profile: Profile, job: Job, company_name: str
) -> GradeAnswer:
    return await ask_structured(
        user_id,
        job_id,
        AiPurpose.grade,
        system_prompt("grade.md", profile, max_flags=MAX_FLAGS, **MAX_POINTS),
        job_text(job, company_name),
        GradeAnswer,
    )
