from pathlib import Path

import pytest
from builders import add_company, add_job, add_match, add_profile, save
from sqlalchemy import select

from app.db import session_factory
from app.enums import JobStatus
from app.matching.search import queue_new_matches
from app.models import Company, Preset, PresetCompany, UserJob
from app.presets.companies import set_preset_companies


@pytest.fixture
async def cti(database: None) -> Preset:
    return await save(Preset(name="CTI", target_titles=["Analyst"]))


async def link(preset: Preset, company: Company) -> None:
    await save(PresetCompany(preset_id=preset.id, company_id=company.id))


async def test_a_preset_searches_only_its_companies_once_it_has_any(
    make_user, matches_of_user, cti
) -> None:
    listed = await add_company(name="Listed")
    wanted = await add_job(listed, title="Analyst")
    other = await add_job(await add_company(name="Other"), title="Analyst")
    before = await make_user()
    assert await matches_of_user(before, cti.id) == {wanted.id, other.id}

    await link(cti, listed)
    on_preset = await make_user()
    on_own = await make_user()
    assert await matches_of_user(on_preset, cti.id) == {wanted.id}
    assert await matches_of_user(on_own, None) == {wanted.id, other.id}


@pytest.fixture
def matches_of_user():
    async def search(user, preset_id: int | None) -> set[int]:
        profile = await add_profile(user.id, preset_id=preset_id, target_titles=["Analyst"])
        async with session_factory() as session:
            await queue_new_matches(session, profile)
            await session.commit()
        async with session_factory() as session:
            rows = await session.execute(select(UserJob.job_id).where(UserJob.user_id == user.id))
            return set(rows.scalars())

    return search


async def test_the_job_list_leaves_out_other_companies_but_keeps_tracked_jobs(
    api_client, make_user, login_as, cti
) -> None:
    listed = await add_company(name="Listed")
    other = await add_company(name="Other")
    await link(cti, listed)
    user = await make_user()
    await add_profile(user.id, preset_id=cti.id)
    await add_match(user.id, (await add_job(listed, title="Shown")).id, score=80)
    await add_match(user.id, (await add_job(other, title="Left out")).id, score=80)
    applied = await add_job(other, title="Applied")
    await add_match(user.id, applied.id, score=80, status=JobStatus.applied)
    await login_as(user)
    items = (await api_client.get("/api/jobs")).json()["items"]
    assert {item["title"] for item in items} == {"Shown", "Applied"}


async def test_a_file_of_names_replaces_a_presets_companies(tmp_path: Path, cti) -> None:
    await link(cti, await add_company(name="Old"))
    await add_company("a", name="Acme")
    await add_company("b", name="Acme")
    path = tmp_path / "names.txt"
    path.write_text("# Vendors\n\nacme\nMissing\n", encoding="utf-8")
    async with session_factory() as session:
        assert await set_preset_companies(session, "CTI", path) == 2
        await session.commit()
    async with session_factory() as session:
        names = await session.scalars(
            select(Company.name).join(PresetCompany, PresetCompany.company_id == Company.id)
        )
        assert list(names) == ["Acme", "Acme"]


async def test_a_file_that_matches_no_company_is_refused(tmp_path: Path, cti) -> None:
    path = tmp_path / "names.txt"
    path.write_text("Missing\n", encoding="utf-8")
    async with session_factory() as session:
        with pytest.raises(ValueError, match="No company named"):
            await set_preset_companies(session, "CTI", path)
