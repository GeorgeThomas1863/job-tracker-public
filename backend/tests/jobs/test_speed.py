from collections.abc import Iterator
from contextlib import contextmanager
from time import perf_counter

import pytest
from sqlalchemy import event, text

from app.db import engine

JOB_COUNT = 200_000
MATCH_COUNT = 5_000
COMPANY_COUNT = 1_000


@pytest.mark.parametrize(
    "query",
    ["", "?sort=salary&direction=asc&show_closed=true", "?search=engineer&sort=title&page=40"],
)
async def test_job_list_stays_fast_with_a_large_job_pool(api_client, make_user, login_as, query):
    user = await make_user()
    await login_as(user)
    await load_jobs(user.id)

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
                    (id, company_id, source_id, url, title, salary, description, posted_at)
                SELECT n, 1 + n % :companies, n::text, 'https://example.com/' || n,
                       'Engineer ' || n, (50 + n % 150) || 'k', repeat('Job text. ', 100),
                       now() - make_interval(days => n % 90)
                FROM generate_series(1, :jobs) AS n
            """),
            {"companies": COMPANY_COUNT, "jobs": JOB_COUNT},
        )
        await connection.execute(
            text("""
                INSERT INTO user_jobs (user_id, job_id, profile_version, score)
                SELECT :user_id, n * :spacing, 1, n % 101
                FROM generate_series(1, :matches) AS n
            """),
            {"user_id": user_id, "spacing": JOB_COUNT // MATCH_COUNT, "matches": MATCH_COUNT},
        )
        await connection.execute(text("ANALYZE companies, jobs, user_jobs"))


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
