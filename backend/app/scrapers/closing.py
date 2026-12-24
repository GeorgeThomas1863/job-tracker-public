from sqlalchemy import Text, any_, literal, update
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Job
from app.models.base import utc_now
from app.models.jobs import IS_OPEN
from app.scrapers.base import BoardListing

MISSES_BEFORE_CLOSING = 2


async def close_missing_jobs(session: AsyncSession, company_id: int, listing: BoardListing) -> int:
    if not is_complete_listing(listing):
        return 0
    # One array parameter, because a board can list more jobs than a query takes parameters.
    listed_ids = literal([job.source_id for job in listing.jobs], ARRAY(Text))
    missing = (
        Job.company_id == company_id,
        ~(Job.source_id == any_(listed_ids)),
        IS_OPEN,
    )
    await session.execute(
        update(Job).where(*missing).values(missed_listings=Job.missed_listings + 1)
    )
    closed = await session.execute(
        update(Job)
        .where(*missing, Job.missed_listings >= MISSES_BEFORE_CLOSING)
        .values(closed_at=utc_now())
        .returning(Job.id)
    )
    return len(closed.all())


def is_complete_listing(listing: BoardListing) -> bool:
    return listing.is_complete and bool(listing.jobs)
