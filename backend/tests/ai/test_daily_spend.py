from collections.abc import Callable
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai import costs
from app.ai.costs import DailySpend, daily_spend
from app.config import Settings
from app.enums import AiPurpose
from app.models.matching import AiUsage


async def test_no_usage_reports_zero_and_the_configured_limit(
    db_session: AsyncSession,
    make_user: Callable,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = await make_user()
    monkeypatch.setattr(settings, "user_daily_ai_limit_usd", 0.35)

    spend = await daily_spend(db_session, user.id)

    assert spend == DailySpend(Decimal(0), Decimal("0.35"))
    assert not spend.is_reached


async def test_spend_sums_only_this_users_current_utc_day(
    db_session: AsyncSession,
    make_user: Callable,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = await make_user()
    other_user = await make_user()
    midnight = datetime(2026, 12, 23, tzinfo=UTC)
    monkeypatch.setattr(costs, "utc_now", lambda: midnight + timedelta(hours=12))
    db_session.add_all(
        [
            usage(user.id, "0.10000001", midnight),
            usage(user.id, "0.20000002", midnight + timedelta(hours=23)),
            usage(user.id, "5", midnight - timedelta(microseconds=1)),
            usage(user.id, "7", midnight + timedelta(days=1)),
            usage(other_user.id, "9", midnight),
        ]
    )
    await db_session.flush()

    spend = await daily_spend(db_session, user.id)

    assert spend.spent_usd == Decimal("0.30000003")
    assert isinstance(spend.spent_usd, Decimal)
    assert isinstance(spend.limit_usd, Decimal)


@pytest.mark.parametrize("spent, reached", [("0.99", False), ("1", True), ("1.01", True)])
def test_daily_spend_is_frozen_and_reaches_the_limit_at_equality(spent: str, reached: bool) -> None:
    spend = DailySpend(Decimal(spent), Decimal(1))

    assert spend.is_reached is reached
    with pytest.raises(FrozenInstanceError):
        spend.spent_usd = Decimal(0)


def usage(user_id: UUID, cost: str, created_at: datetime) -> AiUsage:
    return AiUsage(
        user_id=user_id,
        purpose=AiPurpose.quick_check,
        model="test-model",
        input_tokens=1,
        output_tokens=1,
        cost_usd=Decimal(cost),
        created_at=created_at,
    )
