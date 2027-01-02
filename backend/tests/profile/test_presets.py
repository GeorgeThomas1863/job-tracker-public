import json
from unittest.mock import AsyncMock

import pytest
from builders import add_profile, save
from sqlalchemy import func, select

from app.models import Preset, Profile
from app.presets.starters import add_starter_presets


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


@pytest.fixture
async def cti() -> Preset:
    return await save(Preset(name="CTI", target_titles=["Threat Hunter"], skills=["OSINT"]))


async def test_starting_from_a_preset_confirms_the_profile_and_starts_matching(
    api_client, user, queue, cti
) -> None:
    choice = {"preset_id": cti.id, "target_titles": ["Threat Hunter"]}
    body = (await api_client.put("/api/profile", json=choice)).json()

    assert (body["preset_id"], body["target_titles"]) == (cti.id, ["Threat Hunter"])
    assert body["confirmed_at"] is not None
    assert (await api_client.get("/api/auth/me")).json()["has_confirmed_profile"] is True
    queue.assert_awaited_once_with(user.id)


async def test_a_users_changes_reach_neither_the_preset_nor_others_who_started_from_it(
    api_client, user, make_user, queue, cti, db_session
) -> None:
    other = await make_user()
    await add_profile(other.id, preset_id=cti.id, target_titles=["Threat Hunter"])

    changes = {"preset_id": cti.id, "target_titles": ["Malware Analyst"]}
    saved = (await api_client.put("/api/profile", json=changes)).json()
    assert (saved["preset_id"], saved["target_titles"]) == (cti.id, ["Malware Analyst"])

    [preset] = (await api_client.get("/api/presets")).json()
    assert (preset["target_titles"], preset["skills"]) == (["Threat Hunter"], ["OSINT"])
    untouched = await db_session.get(Profile, other.id)
    assert (untouched.target_titles, untouched.version) == (["Threat Hunter"], 1)


async def test_matching_starts_again_only_when_the_starting_preset_changes(
    api_client, user, queue, cti
) -> None:
    await api_client.put("/api/profile", json={"preset_id": cti.id, "target_titles": ["Nurse"]})
    await api_client.put("/api/profile", json={"preset_id": cti.id, "target_titles": ["Baker"]})
    assert queue.await_count == 1
    left = (await api_client.put("/api/profile", json={"target_titles": ["Baker"]})).json()
    assert left["preset_id"] is None
    assert queue.await_count == 2


async def test_an_unknown_preset_is_not_found(api_client, user, queue, db_session) -> None:
    choice = {"preset_id": 999, "target_titles": ["Nurse"]}
    assert (await api_client.put("/api/profile", json=choice)).status_code == 404
    assert await db_session.get(Profile, user.id) is None


async def test_presets_need_login(api_client, cti) -> None:
    assert (await api_client.get("/api/presets")).status_code == 401


async def test_starter_presets_are_added_once_and_never_overwritten(
    db_session, tmp_path, monkeypatch
) -> None:
    starter_file = tmp_path / "starter_presets.json"
    starters = [
        {
            "name": "Nursing",
            "target_titles": ["Nurse"],
            "radius_miles": 30,
            "include_remote": False,
        },
        {"name": "Teaching", "target_titles": ["Teacher"]},
    ]
    starter_file.write_text(json.dumps(starters), encoding="utf-8")
    monkeypatch.setattr("app.presets.starters.STARTER_FILE", starter_file)

    await add_starter_presets(db_session)
    nursing = await db_session.scalar(select(Preset).where(Preset.name == "Nursing"))
    assert (nursing.zip_code, nursing.radius_miles, nursing.include_remote) == (None, 30, False)
    nursing.target_titles = ["Edited"]
    await db_session.commit()

    await add_starter_presets(db_session)

    await db_session.refresh(nursing)
    assert nursing.target_titles == ["Edited"]
    assert await db_session.scalar(select(func.count()).select_from(Preset)) == 2


async def test_a_missing_starter_file_adds_no_presets(db_session, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("app.presets.starters.STARTER_FILE", tmp_path / "missing.json")

    await add_starter_presets(db_session)

    assert await db_session.scalar(select(func.count()).select_from(Preset)) == 0
