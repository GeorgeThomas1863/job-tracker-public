import json
from decimal import Decimal

import httpx2
import pytest
from anthropic import AsyncAnthropic
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.ai import client
from app.ai.client import AiCallFailed, DailyLimitReached, ask_structured
from app.ai.costs import calculate_cost
from app.ai.fake import fake_answers
from app.enums import AiPurpose
from app.models.matching import AiUsage


class Answer(BaseModel):
    score: int = Field(ge=0, le=100)
    reason: str


GOOD_TEXT = json.dumps({"score": 70, "reason": "Fits"})
USAGE = {"input_tokens": 1000, "output_tokens": 100}


async def test_fake_answers_are_valid_repeatable_and_recorded(make_user, db_session) -> None:
    user = await make_user()

    first = await ask(user, AiPurpose.quick_check)
    second = await ask(user, AiPurpose.quick_check)

    assert first == second
    assert [row.cost_usd for row in await usage_rows(db_session)] == [0, 0]


async def test_fake_cost_reaches_the_limit_and_stops_the_next_call(make_user, db_session) -> None:
    user = await make_user()

    with fake_answers({AiPurpose.quick_check: {"score": 83, "reason": "Fits"}}, cost="1"):
        assert (await ask(user, AiPurpose.quick_check)).score == 83
        with pytest.raises(DailyLimitReached):
            await ask(user, AiPurpose.quick_check)

    assert len(await usage_rows(db_session)) == 1


async def test_live_call_sends_the_model_and_cached_system_prompt(
    make_user, db_session, monkeypatch, settings
) -> None:
    user = await make_user()
    requests = serve(monkeypatch, settings, message(GOOD_TEXT))

    assert (await ask(user, AiPurpose.grade)).score == 70

    body = json.loads(requests[0].content)
    assert body["model"] == "claude-sonnet-5-6"
    assert body["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert body["output_config"]["effort"] == "low"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert [row.cost_usd for row in await usage_rows(db_session)] == [Decimal("0.003")]


@pytest.mark.parametrize(
    "bad_reply",
    [
        httpx2.ConnectError("offline"),
        httpx2.Response(429, json={"error": {"message": "slow down"}}),
        httpx2.Response(529, json={"error": {"message": "overloaded"}}),
    ],
)
async def test_temporary_failures_are_retried(make_user, monkeypatch, settings, bad_reply) -> None:
    user = await make_user()
    requests = serve(monkeypatch, settings, bad_reply, bad_reply, message(GOOD_TEXT))

    assert (await ask(user, AiPurpose.quick_check)).score == 70
    assert len(requests) == 3


@pytest.mark.parametrize(
    "unusable",
    [
        {"text": '{"score": 7', "stop_reason": "max_tokens"},
        {"text": '{"score": 500, "reason": "x"}', "stop_reason": "end_turn"},
        {"text": GOOD_TEXT, "stop_reason": "refusal"},
    ],
)
async def test_unusable_answers_fail_after_three_billed_tries(
    make_user, db_session, monkeypatch, settings, unusable
) -> None:
    user = await make_user()
    requests = serve(monkeypatch, settings, message(**unusable))

    with pytest.raises(AiCallFailed):
        await ask(user, AiPurpose.quick_check)

    assert len(requests) == 3
    assert [row.output_tokens for row in await usage_rows(db_session)] == [100, 100, 100]


@pytest.mark.parametrize(
    "status,detail,expected",
    [
        (401, "invalid x-api-key", "rejected the API key"),
        (400, "Your credit balance is too low", "no credit"),
        (402, "billing problem", "no credit"),
        (400, "bad schema", "HTTP 400"),
    ],
)
async def test_bad_key_credit_or_request_fails_at_once(
    make_user, monkeypatch, settings, status, detail, expected
) -> None:
    user = await make_user()
    reply = httpx2.Response(status, json={"error": {"message": detail}})
    requests = serve(monkeypatch, settings, reply)

    with pytest.raises(AiCallFailed, match=expected):
        await ask(user, AiPurpose.quick_check)

    assert len(requests) == 1


@pytest.mark.parametrize(
    "model,usage,expected",
    [
        ("claude-haiku-5-5", {"input_tokens": 1000, "output_tokens": 100}, "0.00015"),
        ("claude-sonnet-5-6", {"input_tokens": 1000, "output_tokens": 100}, "0.003"),
        ("claude-haiku-5-5", {"input_tokens": 100000}, "0.01"),
        ("claude-haiku-5-5", {"input_tokens": 100001, "output_tokens": 100}, "0.0502505"),
        (
            "claude-haiku-5-5",
            {"cache_creation_input_tokens": 1000, "cache_read_input_tokens": 1000},
            "0.000135",
        ),
        (
            "claude-sonnet-5-6",
            {"cache_creation_input_tokens": 1000, "cache_read_input_tokens": 1000},
            "0.0026",
        ),
        (
            "claude-haiku-5-5",
            {"input_tokens": 1, "cache_read_input_tokens": 100000, "output_tokens": 100},
            "0.0012505",
        ),
    ],
)
def test_prices_include_cache_tokens_and_long_prompts(model, usage, expected) -> None:
    assert calculate_cost(model, usage) == Decimal(expected)


async def ask(user, purpose: AiPurpose) -> Answer:
    return await ask_structured(user.id, None, purpose, "system", "job", Answer)


async def usage_rows(db_session) -> list[AiUsage]:
    return list(await db_session.scalars(select(AiUsage).order_by(AiUsage.id)))


def message(text: str, stop_reason: str = "end_turn") -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "msg_test",
            "type": "message",
            "role": "assistant",
            "model": "test",
            "content": [{"type": "text", "text": text}],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": USAGE,
        },
    )


def serve(monkeypatch, settings, *replies) -> list[httpx2.Request]:
    """Replaces the network with the replies in order, repeating the last one."""
    requests = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        reply = replies[min(len(requests), len(replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        return httpx2.Response(reply.status_code, headers=reply.headers, content=reply.content)

    def build(**options) -> AsyncAnthropic:
        transport = httpx2.MockTransport(handle)
        return AsyncAnthropic(**options, http_client=httpx2.AsyncClient(transport=transport))

    monkeypatch.setattr(client, "AsyncAnthropic", build)
    monkeypatch.setattr(client, "RETRY_DELAYS", (0, 0))
    monkeypatch.setattr(settings, "ai_mode", "live")
    return requests
