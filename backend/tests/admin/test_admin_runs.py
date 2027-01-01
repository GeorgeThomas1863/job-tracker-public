import asyncio

from builders import save
from sqlalchemy import text

from app.db import session_factory
from app.enums import RunStatus, RunTrigger
from app.models import Preset, ScrapeRun


async def test_a_second_active_run_is_refused(admin) -> None:
    first = await admin.post("/api/admin/runs")
    second = await admin.post("/api/admin/runs")
    assert (first.status_code, second.status_code) == (201, 409)
    assert first.json()["status"] == RunStatus.queued


async def test_two_starts_at_the_same_moment_make_one_run(admin) -> None:
    responses = await asyncio.gather(admin.post("/api/admin/runs"), admin.post("/api/admin/runs"))
    assert sorted(response.status_code for response in responses) == [201, 409]
    assert (await admin.get("/api/admin/runs")).json()["total"] == 1


async def test_a_run_left_without_a_task_does_not_block_new_runs(admin) -> None:
    async with session_factory() as session:
        session.add(ScrapeRun(trigger=RunTrigger.manual, status=RunStatus.running))
        await session.commit()
    assert (await admin.post("/api/admin/runs")).status_code == 201
    runs = (await admin.get("/api/admin/runs")).json()["items"]
    assert [run["status"] for run in runs] == [RunStatus.queued, RunStatus.failed]
    assert "abandoned" in runs[1]["error"]


async def test_a_run_whose_task_is_being_worked_on_stays_active(admin) -> None:
    await admin.post("/api/admin/runs")
    async with session_factory() as session:
        await session.execute(text("UPDATE procrastinate_jobs SET status = 'doing'"))
        await session.commit()
    assert (await admin.post("/api/admin/runs")).status_code == 409


async def test_stopping_an_active_run_marks_it_stopping(admin) -> None:
    run_id = (await admin.post("/api/admin/runs")).json()["id"]
    stopped = await admin.post(f"/api/admin/runs/{run_id}/stop")
    assert stopped.json()["status"] == RunStatus.stopping
    assert (await admin.post("/api/admin/runs/999/stop")).status_code == 404


async def test_stopping_a_finished_run_leaves_it_finished(admin) -> None:
    async with session_factory() as session:
        run = ScrapeRun(trigger=RunTrigger.manual, status=RunStatus.finished)
        session.add(run)
        await session.commit()
    stopped = await admin.post(f"/api/admin/runs/{run.id}/stop")
    assert stopped.json()["status"] == RunStatus.finished


async def test_a_run_can_cover_one_preset(admin) -> None:
    cti = await save(Preset(name="CTI", target_titles=["Analyst"]))
    assert (await admin.post("/api/admin/runs", json={"preset_id": 999})).status_code == 404
    started = await admin.post("/api/admin/runs", json={"preset_id": cti.id})
    assert (started.status_code, started.json()["preset_id"]) == (201, cti.id)
