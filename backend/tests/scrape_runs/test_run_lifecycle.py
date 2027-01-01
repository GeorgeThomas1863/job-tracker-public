import asyncio
from collections.abc import Callable

import pytest
from builders import add_profile, save
from sqlalchemy import select, text

from app.admin.runs import stop_run
from app.db import session_factory
from app.enums import BoardStatus, Platform, RunStatus, RunTrigger
from app.models import Preset, PresetCompany, ScrapeRun, ScrapeRunBoard
from app.models.base import utc_now
from app.scrapers import runner


async def queued_match_users() -> list[str]:
    async with session_factory() as session:
        rows = await session.scalars(
            text("SELECT args->>'user_id' FROM procrastinate_jobs WHERE task_name LIKE '%match'")
        )
        return list(rows)


async def test_one_broken_company_does_not_stop_the_run(
    fetcher,
    make_user: Callable,
    login_as: Callable,
    api_client,
    make_company: Callable,
    make_listing: Callable,
    scrape: Callable,
) -> None:
    await make_company("broken")
    await make_company("working")
    fetcher.listings["broken"] = RuntimeError("The site answered\n with nonsense.")
    fetcher.listings["working"] = make_listing("1")
    run = await scrape()
    await login_as(await make_user(is_admin=True))
    body = (await api_client.get(f"/api/admin/runs/{run.id}")).json()
    boards = {board["company_name"]: board for board in body["boards"]}
    assert body["run"]["status"] == RunStatus.finished
    assert (body["run"]["boards_done"], body["run"]["boards_failed"]) == (2, 1)
    assert boards["Broken"]["error"] == "Broken failed: The site answered with nonsense."
    assert boards["Working"]["status"] == BoardStatus.succeeded
    assert boards["Working"]["jobs_new"] == 1


async def test_matching_is_queued_for_users_with_a_confirmed_profile(
    fetcher, make_user: Callable, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    ready = await make_user()
    unconfirmed = await make_user()
    await add_profile(ready.id)
    await add_profile(unconfirmed.id, confirmed=False)
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1")
    await scrape()
    assert await queued_match_users() == [str(ready.id)]


async def test_a_run_gets_a_final_status_when_something_unexpected_fails(
    fetcher,
    monkeypatch: pytest.MonkeyPatch,
    make_user: Callable,
    make_company: Callable,
    make_listing: Callable,
    scrape: Callable,
) -> None:
    async def fail(user_id: object) -> None:
        raise RuntimeError("queue unavailable")

    monkeypatch.setattr(runner, "defer_match", fail)
    user = await make_user()
    await add_profile(user.id)
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1")
    run = await scrape()
    assert run.status == RunStatus.failed
    assert run.error == "Scrape run failed: queue unavailable."
    assert run.finished_at is not None


async def test_stopping_lets_running_boards_finish_and_starts_no_more(
    fetcher,
    monkeypatch: pytest.MonkeyPatch,
    make_company: Callable,
    make_listing: Callable,
    scrape: Callable,
) -> None:
    monkeypatch.setitem(runner.PLATFORM_LIMITS, Platform.greenhouse, 1)
    listing = make_listing("1")

    async def stop_while_listing():
        async with session_factory() as session:
            run_id = await session.scalar(select(ScrapeRun.id))
            stopped = await stop_run(session, run_id)
        assert stopped.status == RunStatus.stopping
        return listing

    for board_id in ("first", "second", "third"):
        await make_company(board_id)
        fetcher.listings[board_id] = stop_while_listing
    run = await scrape()
    assert run.status == RunStatus.stopped
    assert (run.boards_done, run.boards_total, run.jobs_new) == (1, 3, 1)
    assert len(fetcher.listed) == 1


async def test_a_run_picked_up_again_skips_boards_that_have_a_result(
    fetcher, make_company: Callable, make_listing: Callable
) -> None:
    done = await make_company("done")
    await make_company("left")
    fetcher.listings["left"] = make_listing("1")
    async with session_factory() as session:
        run = ScrapeRun(trigger=RunTrigger.manual, status=RunStatus.running, boards_done=1)
        session.add(run)
        await session.flush()
        session.add(
            ScrapeRunBoard(
                run_id=run.id,
                company_id=done.id,
                status=BoardStatus.succeeded,
                finished_at=utc_now(),
            )
        )
        await session.commit()
    await runner.run_scrape(run.id)
    await runner.run_scrape(run.id)
    async with session_factory() as session:
        finished = await session.get(ScrapeRun, run.id)
    assert fetcher.listed == ["left"]
    assert finished.status == RunStatus.finished
    assert (finished.boards_done, finished.boards_total) == (2, 2)


async def test_a_board_waiting_on_a_busy_platform_holds_up_no_other_platform(
    fetcher,
    monkeypatch: pytest.MonkeyPatch,
    make_company: Callable,
    make_listing: Callable,
    scrape: Callable,
) -> None:
    monkeypatch.setattr(runner, "MAX_BOARDS_AT_ONCE", 2)
    monkeypatch.setitem(runner.PLATFORM_LIMITS, Platform.greenhouse, 1)
    other_platform_ran = asyncio.Event()
    busy = []
    most_busy = []

    async def wait_for_other_platform():
        busy.append(1)
        most_busy.append(len(busy))
        await asyncio.wait_for(other_platform_ran.wait(), timeout=5)
        busy.pop()
        return make_listing("1")

    async def list_other_platform():
        other_platform_ran.set()
        return make_listing("2")

    for board_id in ("slow-one", "slow-two"):
        await make_company(board_id)
        fetcher.listings[board_id] = wait_for_other_platform
    await make_company("other", Platform.lever)
    fetcher.listings["other"] = list_other_platform
    run = await scrape()
    assert (run.status, run.boards_failed, max(most_busy)) == (RunStatus.finished, 0, 1)


async def test_a_run_for_a_preset_scrapes_only_its_companies(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    cti = await save(Preset(name="CTI", target_titles=["Analyst"]))
    listed = await make_company("listed")
    await make_company("other")
    await save(PresetCompany(preset_id=cti.id, company_id=listed.id))
    fetcher.listings["listed"] = make_listing("1")
    run = await scrape(cti.id)
    assert fetcher.listed == ["listed"]
    assert (run.status, run.boards_total) == (RunStatus.finished, 1)
    assert run.preset_id == cti.id


async def test_a_run_for_a_preset_without_a_list_is_recorded_as_covering_every_company(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    cti = await save(Preset(name="CTI", target_titles=["Analyst"]))
    for board_id in ("first", "second"):
        await make_company(board_id)
        fetcher.listings[board_id] = make_listing(board_id)
    run = await scrape(cti.id)
    assert (run.boards_done, run.preset_id) == (2, None)
