from uuid import UUID

from pydantic import BaseModel

from app.ai.client import ask_structured
from app.enums import AiPurpose
from app.matching.prompt_text import job_text, system_prompt
from app.models.jobs import Job
from app.models.profile import Profile
from app.schemas.jobs import Score


class QuickAnswer(BaseModel):
    score: Score
    reason: str


async def quick_check(user_id: UUID, profile: Profile, job: Job, company_name: str) -> QuickAnswer:
    return await ask_structured(
        user_id,
        job.id,
        AiPurpose.quick_check,
        system_prompt("quick_check.md", profile),
        job_text(job, company_name),
        QuickAnswer,
    )
