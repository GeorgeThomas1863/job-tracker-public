from sqlalchemy import Row, Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.schemas.common import PAGE_SIZE


async def fetch_page(
    session: AsyncSession, matching: Select, page: int, *order: ColumnElement
) -> tuple[list[Row], int]:
    """One page of the matching rows, and how many rows match in all."""
    total = await session.scalar(select(func.count()).select_from(matching.subquery()))
    paged = matching.order_by(*order).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)
    rows = await session.execute(paged)
    return rows.all(), total
