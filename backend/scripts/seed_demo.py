from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import PURPOSES
from app.auth.passwords import hash_password
from app.config import get_settings
from app.db import engine, session_factory
from app.enums import AiPurpose, DescriptionState, JobStatus, MatchState, Platform
from app.event_loop import run_async
from app.models import Company, Job, Preset, Profile, Town, User, UserJob, ZipCode
from app.models.base import utc_now
from app.places.names import town_search_name
from app.places.place_jobs import place_company_jobs

DEMO_PASSWORD = "demo-password-123"
LOCATIONS = (
    ("Alphaton, TX", False),
    ("Remote, US", True),
    ("Deltaton, CO", False),
    ("Charlieton, IL", None),
)


@dataclass(frozen=True)
class Profession:
    """The plan lists how many jobs of each kind, in job number order."""

    username: str
    target_title: str
    titles: tuple[str, ...]
    companies: tuple[tuple[str, Platform, str | None], ...]
    plan: tuple[tuple[str, int], ...]
    statuses: dict[int, JobStatus]
    top_score: int
    score_step: int


NURSE = Profession(
    username="nurse",
    target_title="Nurse",
    titles=("Registered Nurse", "Charge Nurse", "ICU Nurse", "Nurse Practitioner", "Clinic Nurse"),
    companies=(
        ("Riverside Health", Platform.workday, "riverside.wd5.myworkdayjobs.com"),
        ("Oakview Clinics", Platform.greenhouse, None),
        ("Harbor Care", Platform.lever, None),
        ("Summit Medical", Platform.icims, None),
    ),
    plan=(
        ("graded", 60),
        ("low", 5),
        ("closed", 3),
        ("hidden", 3),
        ("waiting", 4),
        ("failed", 3),
        ("rejected", 2),
    ),
    statuses={
        1: JobStatus.applied,
        2: JobStatus.phone_screen,
        3: JobStatus.offer,
        4: JobStatus.not_interested,
    },
    top_score=99,
    score_step=1,
)
ACCOUNTANT = Profession(
    username="accountant",
    target_title="Accountant",
    titles=("Staff Accountant", "Senior Accountant", "Tax Accountant", "Payroll Accountant"),
    companies=(
        ("Ledgerline Partners", Platform.ashby, None),
        ("Northfield Finance", Platform.oracle, "northfield.fa.us2.oraclecloud.com"),
        ("Brightwater Group", Platform.successfactors, "careers.brightwater.example.com"),
        ("Cedar Accounting", Platform.comeet, None),
    ),
    plan=(
        ("graded", 30),
        ("closed", 2),
        ("hidden", 1),
        ("waiting", 4),
        ("failed", 2),
        ("rejected", 1),
    ),
    statuses={1: JobStatus.applied, 6: JobStatus.phone_screen},
    top_score=95,
    score_step=2,
)


async def seed_demo() -> None:
    try:
        password_hash = await hash_password(DEMO_PASSWORD)
        async with session_factory() as session:
            await add_places(session)
            await add_demo_presets(session)
            await add_user(session, "admin", password_hash, is_admin=True, target_title="Manager")
            for profession in (NURSE, ACCOUNTANT):
                await add_profession(session, profession, password_hash)
            await add_distance_user(session, password_hash)
            await session.commit()
    finally:
        await engine.dispose()


async def add_distance_user(session: AsyncSession, password_hash: str) -> None:
    user_id = await add_user(
        session, "distance-nurse", password_hash, target_title=NURSE.target_title
    )
    nurse_id = await session.scalar(select(User.id).where(User.username == NURSE.username))
    matches = await session.scalars(select(UserJob).where(UserJob.user_id == nurse_id))
    for match in matches:
        values = {}
        for column in UserJob.__table__.columns:
            if column.name not in {"id", "user_id"}:
                values[column.name] = getattr(match, column.name)
        session.add(UserJob(user_id=user_id, **values))


async def add_places(session: AsyncSession) -> None:
    for code, name, state, latitude, longitude in (
        ("00011", "Alphaton", "TX", 10.0, -40.0),
        ("00015", "Deltaton", "CO", 20.0, -40.0),
        ("00016", "Charlieton", "IL", 30.0, -40.0),
    ):
        session.add(ZipCode(code=code, latitude=latitude, longitude=longitude))
        session.add(
            Town(
                name=name,
                search_name=town_search_name(name),
                state=state,
                latitude=latitude,
                longitude=longitude,
            )
        )
    await session.flush()


async def add_demo_presets(session: AsyncSession) -> None:
    for preset in (
        Preset(name="CTI", target_titles=["Cyber Threat Intelligence"]),
        Preset(name="Nursing", target_titles=["Nurse"], radius_miles=30, include_remote=True),
    ):
        existing = await session.scalar(select(Preset.id).where(Preset.name == preset.name))
        if existing is None:
            session.add(preset)
    await session.flush()


async def add_user(
    session: AsyncSession,
    username: str,
    password_hash: str,
    *,
    is_admin: bool = False,
    target_title: str | None = None,
) -> UUID:
    user = User(
        email=f"{username}@example.com",
        username=username,
        password_hash=password_hash,
        is_admin=is_admin,
    )
    session.add(user)
    await session.flush()
    if target_title:
        session.add(Profile(user_id=user.id, target_titles=[target_title], confirmed_at=utc_now()))
    return user.id


async def add_profession(session: AsyncSession, profession: Profession, password_hash: str) -> None:
    user_id = await add_user(
        session, profession.username, password_hash, target_title=profession.target_title
    )
    companies = await add_companies(session, profession)
    now = utc_now()
    number = 0
    for kind, count in profession.plan:
        for _ in range(count):
            company = companies[number % len(companies)]
            job = build_job(profession, number, kind, company, now)
            session.add(job)
            await session.flush()
            session.add(build_match(profession, number, kind, user_id, job.id, now))
            number += 1
    for company in companies:
        await place_company_jobs(session, company.id)


async def add_companies(session: AsyncSession, profession: Profession) -> list[Company]:
    companies = []
    for name, platform, host in profession.companies:
        board_id = "demo-" + name.lower().replace(" ", "-")
        companies.append(Company(name=name, platform=platform, board_id=board_id, host=host))
    session.add_all(companies)
    await session.flush()
    return companies


def build_job(
    profession: Profession, number: int, kind: str, company: Company, now: datetime
) -> Job:
    location, is_remote = LOCATIONS[number % len(LOCATIONS)]
    # Ages repeat every 45 days, so the 7 and 30 day filters each leave some jobs out.
    posted_at = now - timedelta(days=number % 45, hours=1)
    return Job(
        company_id=company.id,
        source_id=f"demo-{number}",
        url=f"https://jobs.example.com/{company.board_id}/{number}",
        title=f"{profession.titles[number % len(profession.titles)]} {number + 1:03}",
        department=profession.target_title,
        location=location,
        country_codes=["US"],
        is_remote=is_remote,
        salary=None if number % 7 == 0 else f"${60_000 + number * 500:,}",
        description=f"Demo posting for a {profession.target_title.lower()} role.",
        description_state=DescriptionState.fetched,
        posted_at=posted_at,
        first_seen_at=posted_at,
        last_seen_at=now,
        closed_at=now if kind == "closed" else None,
    )


def build_match(
    profession: Profession, number: int, kind: str, user_id: UUID, job_id: int, now: datetime
) -> UserJob:
    match = UserJob(user_id=user_id, job_id=job_id, profile_version=1)
    if kind == "waiting":
        match.match_state = MatchState.queued
    elif kind == "failed":
        match.match_state = MatchState.failed
        match.error = "Demo AI failure"
    elif kind == "rejected":
        match.match_state = MatchState.rejected
        match.quick_score = 15
        match.quick_reason = "Demo job outside the profile."
    else:
        score = 10 if kind == "low" else profession.top_score - number * profession.score_step
        fill_grade(match, max(score, 0), now)
        match.hidden_at = now if kind == "hidden" else None
        fill_tracking(match, profession, number, now)
    return match


def fill_grade(match: UserJob, score: int, now: datetime) -> None:
    match.match_state = MatchState.graded
    match.quick_score = score
    match.score = score
    match.category_points = {
        "role_fit": score // 2,
        "salary": None,
        "company": score // 10,
        "location": score // 10,
        "seniority": score // 10,
    }
    match.green_flags = ["Title matches your target"]
    match.red_flags = ["Salary not listed in detail"]
    match.summary = "Sample grade for a demo job."
    match.model = PURPOSES[AiPurpose.grade].model
    match.graded_at = now


def fill_tracking(match: UserJob, profession: Profession, number: int, now: datetime) -> None:
    match.status = profession.statuses.get(number)
    if match.status == JobStatus.applied:
        match.applied_on = now.date()
        match.notes = f"Private note from the {profession.username}"


def main() -> None:
    if get_settings().ai_mode != "fake":
        raise SystemExit("seed_demo adds fake data and runs only with AI_MODE=fake")
    run_async(seed_demo())


if __name__ == "__main__":
    main()
