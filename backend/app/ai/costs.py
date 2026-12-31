from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from app.db import session_factory
from app.enums import AiPurpose
from app.models.matching import AiUsage


@dataclass(frozen=True)
class Price:
    """US dollars per million tokens."""

    input: Decimal
    output: Decimal
    cache_read: Decimal
    long_prompt_input: Decimal
    long_prompt_output: Decimal


HAIKU = "claude-haiku-5-5"
SONNET = "claude-sonnet-5-6"
PRICES = {
    HAIKU: Price(
        input=Decimal("0.10"),
        output=Decimal("0.50"),
        cache_read=Decimal("0.01"),
        long_prompt_input=Decimal("0.50"),
        long_prompt_output=Decimal("2.50"),
    ),
    SONNET: Price(
        input=Decimal(2),
        output=Decimal(10),
        cache_read=Decimal("0.10"),
        long_prompt_input=Decimal(2),
        long_prompt_output=Decimal(10),
    ),
}
LONG_PROMPT_TOKENS = 100_000
CACHE_WRITE_MULTIPLIER = Decimal("1.25")


async def record_usage(
    user_id: UUID,
    job_id: int | None,
    purpose: AiPurpose,
    model: str,
    usage: dict[str, int | None],
    cost: Decimal | None = None,
) -> None:
    async with session_factory() as session:
        session.add(
            AiUsage(
                user_id=user_id,
                job_id=job_id,
                purpose=purpose,
                model=model,
                input_tokens=_prompt_tokens(usage),
                output_tokens=usage.get("output_tokens") or 0,
                cost_usd=calculate_cost(model, usage) if cost is None else cost,
            )
        )
        await session.commit()


def calculate_cost(model: str, usage: dict[str, int | None]) -> Decimal:
    price = PRICES[model]
    is_long = _prompt_tokens(usage) > LONG_PROMPT_TOKENS
    input_price = price.long_prompt_input if is_long else price.input
    output_price = price.long_prompt_output if is_long else price.output
    return (
        (usage.get("input_tokens") or 0) * input_price
        + (usage.get("cache_creation_input_tokens") or 0) * input_price * CACHE_WRITE_MULTIPLIER
        + (usage.get("cache_read_input_tokens") or 0) * price.cache_read
        + (usage.get("output_tokens") or 0) * output_price
    ) / 1_000_000


def _prompt_tokens(usage: dict[str, int | None]) -> int:
    return (
        (usage.get("input_tokens") or 0)
        + (usage.get("cache_creation_input_tokens") or 0)
        + (usage.get("cache_read_input_tokens") or 0)
    )
