from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select

from app.config import get_settings
from app.db import session_factory
from app.matching.grade import GradeAnswer, grade_job
from app.matching.scoring import MAX_POINTS, MAX_SCORE, category_points, total_score
from app.models.auth import User
from app.models.base import utc_now
from app.models.jobs import Job
from app.models.matching import AiUsage
from app.models.profile import Profile

SAMPLE_COMPANY = "Sample Community Services"


async def check_ai() -> None:
    async with _temporary_user() as user_id:
        try:
            grade = await grade_job(user_id, None, _sample_profile(), _sample_job(), SAMPLE_COMPANY)
            _print_grade(grade)
        finally:
            await _print_cost(user_id)


@asynccontextmanager
async def _temporary_user() -> AsyncIterator[UUID]:
    """AI usage needs a user. Deleting this one also deletes the usage rows."""
    name = f"check-ai-{uuid4().hex}"
    # Disabled and without a real password hash, so nobody can log in as it.
    user = User(
        email=f"{name}@check.invalid", username=name, password_hash="!", disabled_at=utc_now()
    )
    async with session_factory() as session:
        session.add(user)
        await session.commit()
    try:
        yield user.id
    finally:
        async with session_factory() as session:
            await session.execute(delete(User).where(User.id == user.id))
            await session.commit()


def _sample_profile() -> Profile:
    return Profile(
        target_titles=["Office Coordinator"],
        skills=["Scheduling", "Bookkeeping", "Customer service"],
        years_experience=4,
        seniority_levels=["mid"],
        home_location="Columbus, Ohio",
        salary_min=45_000,
        salary_target=55_000,
        salary_currency="USD",
    )


def _sample_job() -> Job:
    return Job(
        title="Office Coordinator",
        department="Operations",
        location="Columbus, OH",
        is_remote=False,
        salary="$48,000 - $56,000 a year",
        description=(
            "Keep the front office running. Schedule appointments, order supplies, record "
            "invoices and answer calls from clients. Two or more years of office work needed."
        ),
    )


def _print_grade(grade: GradeAnswer) -> None:
    points = category_points(grade)
    print(f"AI mode: {get_settings().ai_mode}")
    print(f"Score: {total_score(points)} of {MAX_SCORE}")
    for category, value in points.items():
        shown = "unknown" if value is None else f"{value} of {MAX_POINTS[category]}"
        print(f"  {category}: {shown}")
    print(f"Green flags: {'; '.join(grade.green_flags) or 'none'}")
    print(f"Red flags: {'; '.join(grade.red_flags) or 'none'}")
    print(f"Summary: {grade.summary}")


async def _print_cost(user_id: UUID) -> None:
    async with session_factory() as session:
        cost = await session.scalar(
            select(func.coalesce(func.sum(AiUsage.cost_usd), 0)).where(AiUsage.user_id == user_id)
        )
    print(f"Cost: ${cost:.6f}")
