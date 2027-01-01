from collections.abc import Iterator
from contextlib import contextmanager
from time import perf_counter

import pytest
from builders import add_profile, save
from sqlalchemy import event, func, select, text

from app.db import engine, session_factory
from app.matching.search import queue_new_matches
from app.models import Preset, Profile, UserJob, ZipCode

JOB_COUNT = 200_000
MATCH_COUNT = 5_000
COMPANY_COUNT = 1_000


@pytest.mark.parametrize(
    "query",
    ["", "?sort=salary&direction=asc&show_closed=true", "?search=engineer&sort=title&page=40"],
)
@pytest.mark.parametrize("has_area", [False, True], ids=["nationwide", "distance"])
@pytest.mark.parametrize("has_preset", [False, True], ids=["own", "preset"])
async def test_job_list_stays_fast_with_a_large_job_pool(
    api_client, make_user, login_as, query, has_preset, has_area
):
    user = await make_user()
    await login_as(user)
    await load_jobs(user.id)
    if has_preset:
        await put_on_preset(user.id)

    if has_area:
        await set_distance(user.id)
        query = query.replace("page=40", "page=4")

    with recorded_job_queries() as statements:
        started = perf_counter()
        response = await api_client.get(f"/api/jobs{query}")
        seconds = perf_counter() - started

    print(f"Job list {query or '(default)'}: {seconds:.3f}s")
    assert response.status_code == 200, response.text
    assert response.json()["items"]
    assert seconds < 1
    assert len(statements) == 2
    for statement, parameters in statements:
        assert "Seq Scan" not in await jobs_scan_types(statement, parameters)


async def test_finding_new_matches_with_distance_takes_under_five_seconds(make_user):
    user = await make_user()
    await load_jobs(user.id)
    await set_distance(user.id)
    await write_loaded_rows_to_disk()
    async with session_factory() as session:
        profile = await session.get(Profile, user.id)
        before = await session.scalar(select(func.count()).where(UserJob.user_id == user.id))
        started = perf_counter()
        await queue_new_matches(session, profile)
        await session.commit()
        seconds = perf_counter() - started
        after = await session.scalar(select(func.count()).where(UserJob.user_id == user.id))
    print(f"Finding new matches with distance: {seconds:.3f}s")
    assert before < after < JOB_COUNT // 2
    assert seconds < 5


async def set_distance(user_id) -> None:
    await save(ZipCode(code="00013", latitude=10.0, longitude=-40.0))
    async with session_factory() as session:
        profile = await session.get(Profile, user_id)
        if profile is None:
            profile = Profile(user_id=user_id, target_titles=["Engineer"])
            session.add(profile)
        profile.zip_code = "00013"
        profile.radius_miles = 30
        await session.commit()


async def load_jobs(user_id) -> None:
    async with engine.begin() as connection:
        await connection.execute(
            text("""
                INSERT INTO companies (id, name, platform, board_id)
                SELECT n, 'Company ' || n, 'lever', 'board-' || n
                FROM generate_series(1, :companies) AS n
            """),
            {"companies": COMPANY_COUNT},
        )
        await connection.execute(
            text("""
                INSERT INTO jobs
                    (id, company_id, source_id, url, title, salary, description, posted_at,
                     location, description_state)
                SELECT n, 1 + n % :companies, n::text, 'https://example.com/' || n,
                       'Engineer ' || n, (50 + n % 150) || 'k', repeat('Job text. ', 100),
                       now() - make_interval(days => n % 90), 'Known town, NC', 'fetched'
                FROM generate_series(1, :jobs) AS n
            """),
            {"companies": COMPANY_COUNT, "jobs": JOB_COUNT},
        )
        await connection.execute(text("ANALYZE companies, jobs"))
        await connection.execute(
            text("""
                INSERT INTO user_jobs (user_id, job_id, profile_version, score)
                SELECT :user_id, n * :spacing, 1, n % 101
                FROM generate_series(1, :matches) AS n
            """),
            {"user_id": user_id, "spacing": JOB_COUNT // MATCH_COUNT, "matches": MATCH_COUNT},
        )
        await connection.execute(
            text("""
                INSERT INTO job_places (job_id, latitude, longitude)
                SELECT id, 10.0 + (id % 17) * 0.2, -40.0 FROM jobs
            """)
        )
        await connection.execute(text("ANALYZE companies, jobs, user_jobs, job_places"))


async def write_loaded_rows_to_disk() -> None:
    """Otherwise the first query after the load does this work, and its time depends on the disk."""
    async with engine.connect() as connection:
        await connection.execute(text("CHECKPOINT"))


async def put_on_preset(user_id) -> None:
    """The preset lists most companies, so that page 40 still has jobs."""
    preset = await save(Preset(name="CTI", target_titles=["Engineer"]))
    await add_profile(user_id, preset_id=preset.id)
    async with engine.begin() as connection:
        await connection.execute(
            text("""
                INSERT INTO preset_companies (preset_id, company_id)
                SELECT :preset_id, id FROM companies WHERE id % 10 > 0
            """),
            {"preset_id": preset.id},
        )
        await connection.execute(text("ANALYZE preset_companies, profiles"))


@contextmanager
def recorded_job_queries() -> Iterator[list[tuple[str, dict]]]:
    statements = []

    def record(connection, cursor, statement, parameters, context, executemany) -> None:
        if "FROM user_jobs" in statement:
            statements.append((statement, parameters))

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", record)


async def jobs_scan_types(statement: str, parameters: dict) -> set[str]:
    async with engine.connect() as connection:
        result = await connection.exec_driver_sql(f"EXPLAIN (FORMAT JSON) {statement}", parameters)
        nodes = [result.scalar_one()[0]["Plan"]]
    scan_types = set()
    while nodes:
        node = nodes.pop()
        nodes.extend(node.get("Plans", []))
        if node.get("Relation Name") == "jobs":
            scan_types.add(node["Node Type"])
    assert scan_types, "The plan does not read the jobs table"
    return scan_types
