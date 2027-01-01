from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import null, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import PURPOSES
from app.db import session_factory
from app.enums import AiPurpose, MatchState
from app.matching.grade import GradeAnswer
from app.matching.quick_check import QuickAnswer
from app.matching.scoring import category_points, total_score
from app.models.auth import User
from app.models.base import utc_now
from app.models.companies import Company
from app.models.jobs import POSTING_DATE, Job
from app.models.matching import UserJob
from app.models.profile import MATCHABLE_USER, Profile


@dataclass(frozen=True)
class QueuedMatch:
    profile: Profile
    job_id: int
    company_name: str
    profile_version: int
    is_graded: bool


async def find_matchable_profile(session: AsyncSession, user_id: UUID) -> Profile | None:
    return await session.scalar(
        select(Profile)
        .join(User, User.id == Profile.user_id)
        .where(User.id == user_id, *MATCHABLE_USER)
    )


async def queued_job_ids(session: AsyncSession, user_id: UUID) -> list[int]:
    job_ids = await session.scalars(
        select(UserJob.job_id)
        .join(Job, Job.id == UserJob.job_id)
        .where(UserJob.user_id == user_id, UserJob.match_state == MatchState.queued)
        .order_by(POSTING_DATE.desc(), Job.id.desc())
    )
    return list(job_ids)


async def find_queued_match(user_id: UUID, job_id: int) -> QueuedMatch | None:
    async with session_factory() as session:
        profile = await find_matchable_profile(session, user_id)
        result = await session.execute(
            select(Company.name, UserJob.profile_version, UserJob.graded_at)
            .select_from(UserJob)
            .join(Job, Job.id == UserJob.job_id)
            .join(Company, Company.id == Job.company_id)
            .where(
                UserJob.user_id == user_id,
                UserJob.job_id == job_id,
                UserJob.match_state == MatchState.queued,
            )
        )
        row = result.one_or_none()
    if profile is None or row is None:
        return None
    company_name, profile_version, graded_at = row
    return QueuedMatch(profile, job_id, company_name, profile_version, graded_at is not None)


async def is_job_closed(job_id: int) -> bool:
    async with session_factory() as session:
        closed_at = await session.scalar(select(Job.closed_at).where(Job.id == job_id))
    return closed_at is not None


async def save_result(match: QueuedMatch, values: dict[str, object]) -> None:
    async with session_factory() as session:
        await session.execute(
            update(UserJob)
            .where(
                UserJob.user_id == match.profile.user_id,
                UserJob.job_id == match.job_id,
                UserJob.match_state == MatchState.queued,
                # A re-score during the AI call leaves the row queued for the next run.
                UserJob.profile_version == match.profile_version,
            )
            .values(profile_version=match.profile.version, matched_at=utc_now(), **values)
        )
        await session.commit()


def queued_values(profile_version: object) -> dict[str, object]:
    return {"match_state": MatchState.queued, "profile_version": profile_version, "error": None}


def graded_values(quick: QuickAnswer, grade: GradeAnswer) -> dict[str, object]:
    points = category_points(grade)
    return {
        "match_state": MatchState.graded,
        "quick_score": quick.score,
        "quick_reason": quick.reason,
        "score": total_score(points),
        "category_points": points,
        "green_flags": grade.green_flags,
        "red_flags": grade.red_flags,
        "summary": grade.summary,
        "model": PURPOSES[AiPurpose.grade].model,
        "graded_at": utc_now(),
        "error": None,
    }


def rejected_values(quick: QuickAnswer | None = None) -> dict[str, object]:
    return {
        "match_state": MatchState.rejected,
        "quick_score": quick.score if quick else None,
        "quick_reason": quick.reason if quick else None,
        "score": None,
        "category_points": null(),
        "green_flags": [],
        "red_flags": [],
        "summary": None,
        "model": None,
        "graded_at": None,
        "error": None,
    }


def kept_grade_values() -> dict[str, object]:
    return {"match_state": MatchState.graded, "error": None}


def failed_values(error: str) -> dict[str, object]:
    return {"match_state": MatchState.failed, "error": error}
