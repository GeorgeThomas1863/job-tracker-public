import asyncio
import logging
from dataclasses import dataclass
from functools import partial
from uuid import UUID

from anthropic import (
    APIConnectionError,
    APIRequest,
    APIStatusError,
    AsyncAnthropic,
    AsyncAPIResponse,
    AsyncCallNext,
    AuthenticationError,
    InternalServerError,
    PaymentRequiredError,
    RateLimitError,
)
from anthropic.types import ParsedMessage
from pydantic import BaseModel, ValidationError

from app.ai.costs import HAIKU, SONNET, daily_spend, record_usage
from app.ai.fake import fake_cost, make_answer
from app.config import get_settings
from app.db import session_factory
from app.enums import AiPurpose

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ModelChoice:
    model: str
    max_tokens: int
    # Thinking counts toward max_tokens and is billed, so each purpose holds it down.
    thinking_options: dict[str, object]


PURPOSES = {
    AiPurpose.quick_check: ModelChoice(HAIKU, 512, {"thinking": {"type": "disabled"}}),
    AiPurpose.grade: ModelChoice(SONNET, 4096, {"output_config": {"effort": "low"}}),
    AiPurpose.profile_draft: ModelChoice(SONNET, 8192, {"output_config": {"effort": "low"}}),
}
RETRY_DELAYS = (1, 2)


class DailyLimitReached(Exception):
    pass


class AiCallFailed(Exception):
    pass


class UnusableAnswer(Exception):
    pass


async def ask_structured[OutputModel: BaseModel](
    user_id: UUID,
    job_id: int | None,
    purpose: AiPurpose,
    system: str,
    prompt: str,
    output_type: type[OutputModel],
) -> OutputModel:
    for delay in (*RETRY_DELAYS, None):
        await _check_limit(user_id)
        try:
            return await _ask_once(user_id, job_id, purpose, system, prompt, output_type)
        except (
            APIConnectionError,
            RateLimitError,
            InternalServerError,
            ValidationError,
            UnusableAnswer,
        ) as error:
            if delay is None:
                raise AiCallFailed(f"AI {purpose} failed after retries: {error}") from error
            logger.warning("Retrying AI %s for user %s: %s", purpose, user_id, error)
            await asyncio.sleep(delay)
        except APIStatusError as error:
            raise AiCallFailed(_refusal_message(error)) from error


async def _check_limit(user_id: UUID) -> None:
    async with session_factory() as session:
        spend = await daily_spend(session, user_id)
    if spend.is_reached:
        raise DailyLimitReached("Daily AI limit reached. Try again after midnight UTC.")


async def _ask_once[OutputModel: BaseModel](
    user_id: UUID,
    job_id: int | None,
    purpose: AiPurpose,
    system: str,
    prompt: str,
    output_type: type[OutputModel],
) -> OutputModel:
    record = partial(record_usage, user_id, job_id, purpose, PURPOSES[purpose].model)
    if get_settings().ai_mode == "fake":
        await record({}, cost=fake_cost())
        return make_answer(purpose, output_type)
    usages: list[dict[str, int]] = []
    try:
        response = await _request_message(purpose, system, prompt, output_type, usages)
    finally:
        # A cut-off answer makes parse() raise, but it is still billed.
        for usage in usages:
            await record(usage)
    if response.stop_reason != "end_turn":
        raise UnusableAnswer(f"The model stopped with {response.stop_reason}")
    if response.parsed_output is None:
        raise UnusableAnswer("The model returned no structured answer")
    return response.parsed_output


async def _request_message[OutputModel: BaseModel](
    purpose: AiPurpose,
    system: str,
    prompt: str,
    output_type: type[OutputModel],
    usages: list[dict[str, int]],
) -> ParsedMessage[OutputModel]:
    choice = PURPOSES[purpose]
    cached_system = {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
    async with AsyncAnthropic(api_key=get_settings().anthropic_api_key, max_retries=0) as client:
        return await client.with_middleware(partial(_keep_usage, usages)).messages.parse(
            model=choice.model,
            max_tokens=choice.max_tokens,
            system=[cached_system],
            messages=[{"role": "user", "content": prompt}],
            output_format=output_type,
            **choice.thinking_options,
        )


async def _keep_usage(
    usages: list[dict[str, int]], request: APIRequest, call_next: AsyncCallNext
) -> AsyncAPIResponse:
    response = await call_next(request)
    if response.status_code == 200:
        usages.append((await response.json())["usage"])
    return response


def _refusal_message(error: APIStatusError) -> str:
    if isinstance(error, AuthenticationError):
        return "Anthropic rejected the API key. Check ANTHROPIC_API_KEY on the server."
    if isinstance(error, PaymentRequiredError) or "credit balance" in error.message.lower():
        return "The Anthropic account has no credit. Add credit to it."
    return f"Anthropic refused the request (HTTP {error.status_code}): {error.message}"
