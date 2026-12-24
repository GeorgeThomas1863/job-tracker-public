import asyncio
from io import BytesIO
from unittest.mock import AsyncMock

import pytest
from builders import add_company, add_job, add_match, add_profile
from docx import Document
from pypdf import PdfWriter
from sqlalchemy import select

from app.ai.client import AiCallFailed
from app.ai.fake import fake_answers
from app.enums import AiPurpose, JobStatus, MatchState
from app.models.base import utc_now
from app.models.jobs import Job
from app.models.matching import UserJob
from app.models.profile import Profile
from app.profile import resume_text
from app.schemas.profile import ProfileFields

RESUME_LINE = "Registered nurse, 8 years in intensive care"


@pytest.fixture
def queue(monkeypatch) -> AsyncMock:
    mock = AsyncMock()
    monkeypatch.setattr("app.profile.service.defer_match", mock)
    return mock


@pytest.fixture
async def user(make_user, login_as):
    user = await make_user()
    await login_as(user)
    return user


async def test_an_unsaved_profile_reads_as_defaults(api_client, user) -> None:
    body = (await api_client.get("/api/profile")).json()

    assert body["max_posting_age_days"] == 90
    assert body["salary_currency"] == "USD"
    assert body["confirmed_at"] is None
    assert body["has_resume"] is False


async def test_only_the_first_confirmation_starts_matching(
    api_client, user, queue, db_session
) -> None:
    for _ in range(2):
        response = await api_client.put("/api/profile", json={"target_titles": ["Nurse"]})
        assert response.status_code == 200
        assert response.json()["confirmed_at"] is not None

    queue.assert_awaited_once_with(user.id)
    assert (await db_session.get(Profile, user.id)).version == 3


async def test_an_unverified_user_can_save_but_nothing_runs(
    api_client, make_user, login_as, queue
) -> None:
    await login_as(await make_user(verified=False))

    saved = await api_client.put("/api/profile", json={"title_keywords": ["Accounting"]})

    assert saved.status_code == 200
    queue.assert_not_awaited()
    assert (await api_client.post("/api/profile/draft", data={"text": "x"})).status_code == 403
    assert (await api_client.post("/api/profile/rescore")).status_code == 403


async def test_lists_are_trimmed_and_repeats_dropped(api_client, user, queue) -> None:
    payload = {"target_titles": [" Nurse ", "nurse", ""], "skills": [" Care ", "CARE", " "]}

    body = (await api_client.put("/api/profile", json=payload)).json()

    assert body["target_titles"] == ["Nurse"]
    assert body["skills"] == ["Care"]


@pytest.mark.parametrize(
    "fields",
    [
        {"target_titles": [" "]},
        {"target_titles": ["Nurse"], "skills": ["x" * 101]},
        {"target_titles": ["Nurse"], "skills": [str(number) for number in range(51)]},
        {"target_titles": ["Nurse"], "countries": ["ZZ"]},
    ],
)
async def test_invalid_profiles_are_rejected(api_client, user, fields) -> None:
    response = await api_client.put("/api/profile", json=fields)

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)


def pdf_with_text(line: str) -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({line}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R"
            b" /Resources << /Font << /F1 5 0 R >> >> >>"
        ),
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    data = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, content in enumerate(objects, start=1):
        offsets.append(len(data))
        data += b"%d 0 obj\n%s\nendobj\n" % (number, content)
    table_start = len(data)
    data += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for offset in offsets:
        data += b"%010d 00000 n \n" % offset
    data += b"trailer\n<< /Size %d /Root 1 0 R >>\n" % (len(objects) + 1)
    data += b"startxref\n%d\n%%%%EOF" % table_start
    return bytes(data)


def docx_with_text(line: str) -> bytes:
    document = Document()
    document.add_table(rows=1, cols=1).cell(0, 0).text = line
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def pdf_without_text(password: str | None = None) -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    if password:
        writer.encrypt(password)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


@pytest.mark.parametrize("build", [pdf_with_text, docx_with_text])
async def test_a_resume_file_drafts_fields_and_keeps_only_its_text(
    api_client, user, db_session, build
) -> None:
    # The name is wrong on purpose: the content decides the file type.
    files = {"file": ("resume.txt", build(RESUME_LINE))}

    response = await api_client.post("/api/profile/draft", files=files)

    assert response.status_code == 200
    assert response.json()["target_titles"] == ["Project Manager"]
    assert response.json()["wants"] is None
    row = await db_session.get(Profile, user.id)
    assert row.resume_text == RESUME_LINE
    assert row.target_titles == []
    assert row.confirmed_at is None
    assert (await api_client.get("/api/profile")).json()["has_resume"] is True


async def test_pasted_text_is_drafted_and_can_be_deleted(api_client, user) -> None:
    drafted = await api_client.post("/api/profile/draft", data={"text": RESUME_LINE})

    assert drafted.status_code == 200
    assert (await api_client.delete("/api/profile/resume")).status_code == 204
    assert (await api_client.get("/api/profile")).json()["has_resume"] is False


@pytest.mark.parametrize(
    "data,expected",
    [
        (b"plain words", "PDF or DOCX"),
        (b"%PDF-1.4 broken", "could not be read"),
        (b"PK broken", "could not be read"),
        (pdf_without_text(), "No text was found"),
        (pdf_without_text("secret"), "encrypted"),
        (docx_with_text(""), "No text was found"),
        (b"%PDF-" + b"x" * (5 * 1024 * 1024), "over 5 MB"),
    ],
    ids=["other-type", "bad-pdf", "bad-docx", "image-only", "encrypted", "empty", "too-big"],
)
async def test_unusable_files_say_what_to_do(api_client, user, data, expected) -> None:
    response = await api_client.post("/api/profile/draft", files={"file": ("resume.pdf", data)})

    assert response.status_code == 422
    assert expected in response.json()["detail"]
    assert "paste" in response.json()["detail"].lower()


@pytest.mark.parametrize("text", [None, "   ", "x" * 50_001])
async def test_missing_blank_or_huge_text_is_rejected(api_client, user, text) -> None:
    data = {} if text is None else {"text": text}

    assert (await api_client.post("/api/profile/draft", data=data)).status_code == 422


async def test_a_spent_daily_limit_blocks_drafting(api_client, user) -> None:
    with fake_answers(cost="1"):
        await api_client.post("/api/profile/draft", data={"text": RESUME_LINE})
        response = await api_client.post("/api/profile/draft", data={"text": RESUME_LINE})

    assert response.status_code == 429


async def test_a_second_draft_is_refused_while_one_runs(api_client, user, monkeypatch) -> None:
    started, finish = asyncio.Event(), asyncio.Event()

    async def slow_draft(user_id, resume):
        started.set()
        await finish.wait()
        return ProfileFields()

    monkeypatch.setattr("app.profile.service.draft_profile", slow_draft)
    data = {"text": RESUME_LINE}
    first = asyncio.create_task(api_client.post("/api/profile/draft", data=data))
    await started.wait()
    second = await api_client.post("/api/profile/draft", data=data)
    finish.set()

    assert second.status_code == 409
    assert (await first).status_code == 200
    assert (await api_client.post("/api/profile/draft", data=data)).status_code == 200


async def test_the_ai_provider_reason_is_not_shown(api_client, user, monkeypatch) -> None:
    failure = AiCallFailed("The Anthropic account has no credit.")
    monkeypatch.setattr("app.profile.service.draft_profile", AsyncMock(side_effect=failure))

    response = await api_client.post("/api/profile/draft", data={"text": RESUME_LINE})

    assert response.status_code == 502
    assert "credit" not in response.json()["detail"]


@pytest.mark.parametrize(
    "fields",
    [
        {"years_experience": 2**31},
        {"salary_min": 2**31},
        {"salary_target": 2**31},
        {"summary": "a\x00b"},
        {"skills": ["a\x00b"]},
        {"salary_currency": "DOLLARS"},
        {"countries": ["US"] * 251},
    ],
)
async def test_values_the_database_cannot_hold_are_refused(api_client, user, fields) -> None:
    body = {"target_titles": ["Nurse"], **fields}

    assert (await api_client.put("/api/profile", json=body)).status_code == 422


@pytest.mark.parametrize("has_length", [True, False])
async def test_a_body_over_6_mb_is_refused(api_client, has_length) -> None:
    body = b"x" * (6 * 1024 * 1024 + 1)

    async def stream():
        yield body

    response = await api_client.post(
        "/api/auth/login",
        content=body if has_length else stream(),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 413
    assert response.json()["detail"]


def test_a_long_document_is_read_only_until_it_is_too_long() -> None:
    read = []

    def pages():
        for number in range(10):
            read.append(number)
            yield "x" * 30_000

    resume_text._join_up_to_limit(pages())

    assert len(read) == 2


async def test_draft_lists_are_cleaned_to_the_profile_limits(api_client, user) -> None:
    answer = {
        "target_titles": [" Nurse ", "nurse", "x" * 101],
        "title_keywords": [],
        "skills": [str(number) for number in range(60)],
        "preferred_industries": [],
        "seniority_levels": [],
        "years_experience": None,
        "summary": None,
        "home_location": None,
    }

    with fake_answers({AiPurpose.profile_draft: answer}):
        body = (await api_client.post("/api/profile/draft", data={"text": "x"})).json()

    assert body["target_titles"] == ["Nurse"]
    assert len(body["skills"]) == 50


async def test_rescore_queues_open_untouched_matches_and_keeps_scores(
    api_client, user, queue, db_session
) -> None:
    company = await add_company("acme", name="Acme")
    await add_profile(user.id, confirmed=False)
    cases = {
        "open": ({}, {}),
        "hidden": ({}, {"hidden_at": utc_now()}),
        "applied": ({}, {"status": JobStatus.applied}),
        "closed": ({"closed_at": utc_now()}, {}),
    }
    for name, (job_values, match_values) in cases.items():
        job = await add_job(company, title=name, **job_values)
        await add_match(user.id, job.id, match_state=MatchState.graded, score=80, **match_values)

    response = await api_client.post("/api/profile/rescore")

    assert response.status_code == 202
    assert response.json() == {"queued": 1}
    queue.assert_awaited_once_with(user.id)
    rows = await db_session.execute(
        select(Job.title, UserJob.match_state, UserJob.score)
        .join(UserJob, UserJob.job_id == Job.id)
        .execution_options(populate_existing=True)
    )
    states = {title: (state, score) for title, state, score in rows}
    assert states["open"] == (MatchState.queued, 80)
    for name in ("hidden", "applied", "closed"):
        assert states[name] == (MatchState.graded, 80)
