from uuid import UUID

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.db import session_factory
from app.enums import MatchState
from app.models.base import utc_now
from app.models.matching import MatchRun, UserJob
from app.schemas.jobs import MatchProgress


async def start_match_run(user_id: UUID) -> None:
    times = {"started_at": utc_now(), "finished_at": None}
    statement = insert(MatchRun).values(user_id=user_id, **times)
    async with session_factory() as session:
        await session.execute(
            statement.on_conflict_do_update(index_elements=[MatchRun.user_id], set_=times)
        )
        await session.commit()


async def finish_match_run(user_id: UUID) -> None:
    async with session_factory() as session:
        await session.execute(
            update(MatchRun).where(MatchRun.user_id == user_id).values(finished_at=utc_now())
        )
        await session.commit()


async def read_match_progress(session: AsyncSession, user_id: UUID) -> MatchProgress | None:
    run = await session.get(MatchRun, user_id)
    if run is None:
        return None
    is_checked = UserJob.matched_at >= run.started_at
    # A re-score can queue a job again that this run already checked.
    is_waiting = and_(
        UserJob.match_state == MatchState.queued,
        or_(UserJob.matched_at.is_(None), UserJob.matched_at < run.started_at),
    )
    result = await session.execute(
        select(
            func.count().filter(is_checked).label("checked"),
            func.count().filter(is_waiting).label("waiting"),
            func.count().filter(UserJob.graded_at >= run.started_at).label("graded"),
            _count_checked(is_checked, MatchState.rejected).label("rejected"),
            _count_checked(is_checked, MatchState.failed).label("failed"),
        ).where(UserJob.user_id == user_id)
    )
    counts = result.one()
    return MatchProgress(
        started_at=run.started_at,
        finished_at=run.finished_at,
        total=counts.checked + (counts.waiting if run.finished_at is None else 0),
        checked=counts.checked,
        graded=counts.graded,
        rejected=counts.rejected,
        failed=counts.failed,
    )


def _count_checked(is_checked: ColumnElement, state: MatchState) -> ColumnElement:
    return func.count().filter(and_(is_checked, UserJob.match_state == state))
