from uuid import UUID

from sqlalchemy import Row, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.costs import daily_spend
from app.enums import ACTIVE_STATUSES, MatchState
from app.models.matching import NOT_HIDDEN, UserJob
from app.queue import has_unfinished_match
from app.schemas.jobs import JobSummary


async def get_summary(session: AsyncSession, user_id: UUID) -> JobSummary:
    counts = await count_matches(session, user_id)
    spend = await daily_spend(session, user_id)
    return JobSummary(
        total_scored=counts.total_scored,
        active_applications=counts.active_applications,
        waiting=counts.waiting,
        is_matching=await has_unfinished_match(session, user_id),
        limit_reached=spend.is_reached,
        daily_spend_usd=float(spend.spent_usd),
        daily_limit_usd=float(spend.limit_usd),
    )


async def count_matches(session: AsyncSession, user_id: UUID) -> Row:
    is_active = UserJob.status.in_(ACTIVE_STATUSES)
    result = await session.execute(
        select(
            func.count().filter(UserJob.score.is_not(None)).label("total_scored"),
            # Hidden jobs are left out so the number matches the Applications view.
            func.count().filter(is_active, NOT_HIDDEN).label("active_applications"),
            func.count().filter(UserJob.match_state == MatchState.queued).label("waiting"),
        ).where(UserJob.user_id == user_id)
    )
    return result.one()
