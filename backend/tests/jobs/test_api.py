from datetime import timedelta

import pytest
from builders import add_profile, save
from sqlalchemy import text

from app.db import session_factory
from app.enums import JobStatus
from app.models import Company, JobPlace, Profile, ZipCode
from app.models.base import utc_now
from app.queue import defer_match


async def test_every_job_route_requires_login(api_client):
    for path in ("/api/jobs", "/api/jobs/summary", "/api/jobs/1"):
        assert (await api_client.get(path)).status_code == 401
    assert (await api_client.patch("/api/jobs/1", json={})).status_code == 401


async def test_another_users_job_cannot_be_read_or_changed(
    api_client, make_user, login_as, add_job
):
    owner = await make_user()
    job = await add_job(owner, notes="private", status=JobStatus.offer)
    await login_as(await make_user())
    path = f"/api/jobs/{job.id}"
    assert (await api_client.get(path)).status_code == 404
    assert (await api_client.patch(path, json={"notes": "stolen"})).status_code == 404
    assert (await api_client.get("/api/jobs")).json()["total"] == 0
    await login_as(owner)
    assert (await api_client.get(path)).json()["notes"] == "private"


async def test_a_shared_job_shows_each_user_only_his_or_her_own_tracking(
    api_client, make_user, login_as, add_job, add_match
):
    owner = await make_user()
    other = await make_user()
    job = await add_job(owner, score=90, notes="private", status=JobStatus.offer)
    await add_match(other, job, score=35)
    await login_as(other)
    detail = (await api_client.get(f"/api/jobs/{job.id}")).json()
    assert (detail["score"], detail["status"], detail["notes"]) == (35, None, "")
    items = (await api_client.get("/api/jobs")).json()["items"]
    assert [(item["score"], item["status"]) for item in items] == [(35, None)]


async def test_applied_date_and_notes_stay_after_a_reload(api_client, make_user, login_as, add_job):
    user = await make_user()
    job = await add_job(user)
    await login_as(user)
    path = f"/api/jobs/{job.id}"
    changes = {"status": "applied", "notes": "Call Friday"}
    assert (await api_client.patch(path, json=changes)).status_code == 200
    detail = (await api_client.get(path)).json()
    assert detail["status"] == "applied"
    assert detail["notes"] == "Call Friday"
    assert detail["applied_on"] == str(utc_now().date())


async def test_applied_date_is_only_filled_when_empty_and_not_sent(
    api_client, make_user, login_as, add_job
):
    user = await make_user()
    job = await add_job(user)
    await login_as(user)
    path = f"/api/jobs/{job.id}"

    async def applied_on_after(changes: dict) -> str | None:
        return (await api_client.patch(path, json=changes)).json()["applied_on"]

    assert await applied_on_after({"status": "applied", "applied_on": None}) is None
    assert await applied_on_after({"applied_on": "2025-01-02"}) == "2025-01-02"
    assert await applied_on_after({"status": "applied"}) == "2025-01-02"
    assert await applied_on_after({"status": None}) == "2025-01-02"


async def test_jobs_abroad_are_listed_only_when_tracked_or_remote(
    api_client, make_user, login_as, add_job
):
    user = await make_user()
    remote = await add_job(user, country_codes=["DE"], is_remote=True)
    tracked = await add_job(user, country_codes=["DE"], status=JobStatus.applied)
    await add_job(user, country_codes=["DE"])
    await login_as(user)
    items = (await api_client.get("/api/jobs")).json()["items"]
    assert {item["id"] for item in items} == {remote.id, tracked.id}


async def test_restoring_a_hidden_job_brings_back_its_status(
    api_client, make_user, login_as, add_job
):
    user = await make_user()
    job = await add_job(user, status=JobStatus.phone_screen)
    await login_as(user)
    path = f"/api/jobs/{job.id}"
    await api_client.patch(path, json={"is_hidden": True})
    assert (await api_client.get("/api/jobs")).json()["total"] == 0
    hidden = (await api_client.get("/api/jobs?show_hidden=true")).json()["items"]
    assert [item["id"] for item in hidden] == [job.id]
    await api_client.patch(path, json={"is_hidden": False})
    restored = (await api_client.get("/api/jobs")).json()["items"]
    assert [item["status"] for item in restored] == ["phone_screen"]


@pytest.mark.parametrize("body", [{"notes": None}, {"is_hidden": None}, {"status": "invalid"}])
async def test_invalid_changes_are_refused(api_client, make_user, login_as, add_job, body):
    user = await make_user()
    job = await add_job(user)
    await login_as(user)
    assert (await api_client.patch(f"/api/jobs/{job.id}", json=body)).status_code == 422


async def test_an_impossibly_large_job_id_is_refused(api_client, make_user, login_as):
    await login_as(await make_user())
    assert (await api_client.get("/api/jobs/99999999999")).status_code == 422


async def test_default_view_and_each_filter(api_client, make_user, login_as, add_job):
    user = await make_user()
    await login_as(user)
    now = utc_now()
    ordinary = await add_job(user, title="100%_ Engineer", is_remote=True)
    await add_job(user, title="100xx Engineer", score=10)
    closed = await add_job(user, title="Closed", closed_at=now)
    tracked = await add_job(user, score=0, status=JobStatus.not_interested, closed_at=now)
    active = await add_job(
        user,
        score=None,
        status=JobStatus.offer,
        company_name="Acme",
        posted_at=now - timedelta(days=40),
    )
    hidden = await add_job(user, hidden_at=now)
    cases = [
        ({}, {ordinary.id, tracked.id, active.id}),
        ({"show_closed": "true"}, {ordinary.id, closed.id, tracked.id, active.id}),
        ({"show_hidden": "true"}, {hidden.id}),
        ({"search": "%_"}, {ordinary.id}),
        ({"search": "ENGINEER"}, {ordinary.id, tracked.id, active.id}),
        ({"search": "acme"}, {active.id}),
        ({"status": "not_interested"}, {tracked.id}),
        ({"active_only": "true"}, {active.id}),
        ({"min_score": 100}, {tracked.id, active.id}),
        ({"remote_only": "true"}, {ordinary.id}),
        ({"posted_within_days": 7}, {ordinary.id, tracked.id}),
    ]
    for query, expected in cases:
        response = await api_client.get("/api/jobs", params=query)
        assert response.status_code == 200, response.text
        page = response.json()
        assert page["total"] == len(expected), query
        assert {item["id"] for item in page["items"]} == expected, query


async def test_pages_hold_fifty_jobs_without_repeats(api_client, make_user, login_as, add_job):
    user = await make_user()
    await login_as(user)
    expected = [(await add_job(user)).id for _ in range(51)]
    first = (await api_client.get("/api/jobs")).json()
    second = (await api_client.get("/api/jobs?page=2")).json()
    assert (first["total"], first["page_size"], second["page"]) == (51, 50, 2)
    assert [item["id"] for item in first["items"] + second["items"]] == expected


@pytest.mark.parametrize("sort", ["score", "title", "company", "location", "salary", "posted"])
async def test_sorting_keeps_nulls_last_and_breaks_ties_by_id(
    api_client, make_user, login_as, add_job, sort
):
    user = await make_user()
    await login_as(user)
    now = utc_now()
    low = await add_job(
        user,
        title="a",
        company_name="a",
        location="a",
        salary="90k",
        posted_at=now - timedelta(days=1),
        score=30,
        status=JobStatus.applied,
    )
    high_fields = {
        "title": "B",
        "company_name": "B",
        "location": "B",
        "posted_at": now,
        "score": 80,
        "status": JobStatus.applied,
    }
    high = await add_job(user, salary="$120,000", **high_fields)
    tie = await add_job(user, salary="120k", **high_fields)
    # A title and a company are never empty, so this job sorts by its letter there.
    missing = await add_job(
        user,
        title="z",
        company_name="z",
        score=None,
        status=JobStatus.applied,
        salary="Competitive",
    )
    ascending = [low.id, high.id, tie.id, missing.id]
    descending = [high.id, tie.id, low.id, missing.id]
    if sort in ("title", "company"):
        descending = [missing.id, high.id, tie.id, low.id]
    for direction, expected in (("asc", ascending), ("desc", descending)):
        query = {"sort": sort, "direction": direction}
        items = (await api_client.get("/api/jobs", params=query)).json()["items"]
        assert [item["id"] for item in items] == expected, direction


async def test_salary_sorts_by_its_first_amount(api_client, make_user, login_as, add_job):
    user = await make_user()
    await login_as(user)
    salaries = [
        "120 monthly",
        "$95,000 - $200,000",
        "USD 100-130k",
        "€110K to €140K",
        "$150k, 2 openings",
        "$1.2M",
    ]
    expected = [(await add_job(user, salary=salary)).id for salary in salaries]
    response = await api_client.get("/api/jobs?sort=salary&direction=asc")
    assert [item["id"] for item in response.json()["items"]] == expected


async def test_status_sorts_by_stage(api_client, make_user, login_as, add_job):
    user = await make_user()
    await login_as(user)
    stages = [(await add_job(user, status=status)).id for status in JobStatus]
    missing = await add_job(user)
    for direction, expected in (("asc", stages), ("desc", stages[::-1])):
        query = {"sort": "status", "direction": direction}
        items = (await api_client.get("/api/jobs", params=query)).json()["items"]
        assert [item["id"] for item in items] == [*expected, missing.id]


async def test_summary_counts_only_this_users_jobs(api_client, make_user, login_as, add_job):
    user = await make_user()
    await login_as(user)
    await add_job(user, status=JobStatus.applied)
    await add_job(user, status=JobStatus.offer, hidden_at=utc_now(), score=None)
    await add_job(await make_user())
    summary = (await api_client.get("/api/jobs/summary")).json()
    assert (summary["total_scored"], summary["active_applications"], summary["waiting"]) == (
        1,
        1,
        2,
    )


async def test_summary_reports_matching_while_a_task_is_waiting_or_running(
    api_client, make_user, login_as, db_session
):
    user = await make_user()
    await login_as(user)

    async def is_matching() -> bool:
        return (await api_client.get("/api/jobs/summary")).json()["is_matching"]

    await defer_match((await make_user()).id)
    assert await is_matching() is False
    task = await defer_match(user.id)
    for state in ("todo", "doing", "succeeded"):
        await db_session.execute(
            text("UPDATE procrastinate_jobs SET status=:state WHERE id=:id"),
            {"state": state, "id": task},
        )
        await db_session.commit()
        assert await is_matching() is (state != "succeeded")


async def test_the_list_carries_what_the_table_shows_of_each_job(
    api_client, make_user, login_as, add_job
):
    user = await make_user()
    await login_as(user)
    await add_job(user, notes="Call Friday")
    [item] = (await api_client.get("/api/jobs")).json()["items"]
    assert (item["notes"], item["url"]) == ("Call Friday", "https://example.com/job")
    assert item["category_points"] is None


async def test_applying_uses_the_users_own_date(api_client, make_user, login_as, add_job):
    user = await make_user()
    await login_as(user)
    job = await add_job(user)
    changes = {"status": "applied", "local_date": "2025-03-04"}

    reply = await api_client.patch(f"/api/jobs/{job.id}", json=changes)

    assert reply.json()["applied_on"] == "2025-03-04"


@pytest.mark.parametrize("notes", ["x" * 20_001, "a\x00b"])
async def test_unstorable_notes_are_refused(api_client, make_user, login_as, add_job, notes):
    user = await make_user()
    await login_as(user)
    job = await add_job(user)

    reply = await api_client.patch(f"/api/jobs/{job.id}", json={"notes": notes})

    assert reply.status_code == 422


@pytest.mark.parametrize("path", ["/api/jobs/2147483648", "/api/jobs?search=a%00b"])
async def test_unstorable_job_requests_are_refused(api_client, make_user, login_as, path):
    await login_as(await make_user())

    assert (await api_client.get(path)).status_code == 422


async def test_narrowing_distance_hides_far_jobs_but_keeps_tracking_and_nearest_distance(
    api_client, make_user, login_as, add_job
):
    user = await make_user()
    await login_as(user)
    await save(ZipCode(code="00013", latitude=10.0, longitude=-40.0))
    await add_profile(user.id, zip_code="00013", radius_miles=30)
    near = await add_job(user, location="Two towns, NC", description_state="fetched")
    far = await add_job(user, location="Far town, NC", description_state="fetched")
    tracked = await add_job(user, status=JobStatus.applied, description_state="fetched")
    remote = await add_job(user, is_remote=True, description_state="fetched")
    unknown = await add_job(user, location="Building A", description_state="fetched")
    for job in (near, far, tracked):
        await save(JobPlace(job_id=job.id, latitude=10.347, longitude=-40.0))
    await save(JobPlace(job_id=near.id, latitude=10.02, longitude=-40.0))
    items = (await api_client.get("/api/jobs")).json()["items"]
    assert {item["id"] for item in items} == {near.id, far.id, tracked.id, remote.id}
    distances = {item["id"]: item["distance_miles"] for item in items}
    assert distances == {near.id: 1, far.id: 24, tracked.id: 24, remote.id: None}
    assert (await api_client.get(f"/api/jobs/{far.id}")).json()["distance_miles"] == 24
    async with session_factory() as session:
        profile = await session.get(Profile, user.id)
        profile.radius_miles = 20
        profile.include_remote = False
        await session.commit()
    items = (await api_client.get("/api/jobs")).json()["items"]
    assert {item["id"] for item in items} == {near.id, tracked.id}
    patched = await api_client.patch(f"/api/jobs/{far.id}", json={"status": "applied"})
    assert patched.status_code == 200
    assert patched.json()["distance_miles"] == 24
    async with session_factory() as session:
        profile = await session.get(Profile, user.id)
        profile.zip_code = None
        profile.radius_miles = None
        await session.commit()
    items = (await api_client.get("/api/jobs")).json()["items"]
    assert {item["id"] for item in items} == {near.id, far.id, tracked.id, remote.id, unknown.id}
    assert all(item["distance_miles"] is None for item in items)


async def test_company_home_distance_is_shown_but_unplaced_remote_distance_is_null(
    api_client, make_user, login_as, add_job
):
    user = await make_user()
    await login_as(user)
    await save(ZipCode(code="00013", latitude=10.0, longitude=-40.0))
    await add_profile(user.id, zip_code="00013", radius_miles=30)
    home = await add_job(user, location="Building A", description_state="fetched")
    remote = await add_job(user, is_remote=True, description_state="fetched")
    async with session_factory() as session:
        for job in (home, remote):
            (await session.get(Company, job.company_id)).home_zip = "00013"
        await session.commit()
    items = (await api_client.get("/api/jobs")).json()["items"]
    assert {item["id"]: item["distance_miles"] for item in items} == {home.id: 0, remote.id: None}
