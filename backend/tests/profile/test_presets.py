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


async def test_choosing_a_preset_confirms_the_profile_and_starts_matching(
    api_client, user, queue, cti
) -> None:
    body = (await api_client.put("/api/profile/preset", json={"preset_id": cti.id})).json()

    assert (body["preset_id"], body["target_titles"]) == (cti.id, ["Threat Hunter"])
    assert body["confirmed_at"] is not None
    assert (await api_client.get("/api/auth/me")).json()["has_confirmed_profile"] is True
    queue.assert_awaited_once_with(user.id)


async def test_an_unverified_user_can_choose_but_nothing_runs(
    api_client, make_user, login_as, queue, cti
) -> None:
    await login_as(await make_user(verified=False))

    response = await api_client.put("/api/profile/preset", json={"preset_id": cti.id})

    assert response.status_code == 200
    queue.assert_not_awaited()


async def test_editing_a_preset_changes_it_for_everyone_on_it(
    api_client, user, make_user, queue, cti, db_session
) -> None:
    editor = (await api_client.put("/api/profile/preset", json={"preset_id": cti.id})).json()
    on_preset = await make_user()
    on_own = await make_user()
    await add_profile(on_preset.id, preset_id=cti.id, target_titles=["Threat Hunter"])
    await add_profile(on_own.id, target_titles=["Nurse"])

    edit = {"target_titles": ["Malware Analyst"], "profile_version": editor["version"]}
    saved = (await api_client.put(f"/api/presets/{cti.id}", json=edit)).json()
    assert (saved["preset_id"], saved["target_titles"]) == (cti.id, ["Malware Analyst"])
    assert saved["version"] == editor["version"] + 1

    listed = (await api_client.get("/api/presets")).json()
    assert [(preset["name"], preset["target_titles"]) for preset in listed] == [
        ("CTI", ["Malware Analyst"])
    ]
    changed = await db_session.get(Profile, on_preset.id)
    assert (changed.target_titles, changed.version) == (["Malware Analyst"], 2)
    assert (await db_session.get(Profile, on_own.id)).target_titles == ["Nurse"]


async def test_an_edit_that_started_before_another_users_edit_is_rejected(
    api_client, user, make_user, login_as, queue, cti
) -> None:
    choice = {"preset_id": cti.id}
    opened = (await api_client.put("/api/profile/preset", json=choice)).json()
    await login_as(await make_user())
    other = (await api_client.put("/api/profile/preset", json=choice)).json()
    newer = {"target_titles": ["Malware Analyst"], "profile_version": other["version"]}
    assert (await api_client.put(f"/api/presets/{cti.id}", json=newer)).status_code == 200

    await login_as(user)
    older = {"target_titles": ["Threat Hunter"], "profile_version": opened["version"]}
    rejected = await api_client.put(f"/api/presets/{cti.id}", json=older)

    assert rejected.status_code == 409
    assert "changed after you opened it" in rejected.json()["detail"]
    profile = (await api_client.get("/api/profile")).json()
    assert profile["target_titles"] == ["Malware Analyst"]


async def test_a_preset_the_user_has_left_cannot_be_edited(api_client, user, queue, cti) -> None:
    await api_client.put("/api/profile/preset", json={"preset_id": cti.id})
    own = (await api_client.put("/api/profile", json={"target_titles": ["Nurse"]})).json()
    edit = {"target_titles": ["Nurse"], "profile_version": own["version"]}
    assert (await api_client.put(f"/api/presets/{cti.id}", json=edit)).status_code == 409


async def test_saving_an_own_profile_leaves_the_preset_and_its_later_edits(
    api_client, user, make_user, login_as, queue, cti
) -> None:
    await api_client.put("/api/profile/preset", json={"preset_id": cti.id})
    own = (await api_client.put("/api/profile", json={"target_titles": ["Nurse"]})).json()
    await login_as(await make_user())
    other = (await api_client.put("/api/profile/preset", json={"preset_id": cti.id})).json()
    edit = {"target_titles": ["Malware Analyst"], "profile_version": other["version"]}
    assert (await api_client.put(f"/api/presets/{cti.id}", json=edit)).status_code == 200

    await login_as(user)
    profile = (await api_client.get("/api/profile")).json()
    assert own["preset_id"] is None
    assert (profile["preset_id"], profile["target_titles"]) == (None, ["Nurse"])


async def test_an_unknown_preset_is_not_found(api_client, user, queue) -> None:
    fields = {"target_titles": ["Nurse"], "profile_version": 1}
    assert (await api_client.put("/api/presets/999", json=fields)).status_code == 404
    chosen = await api_client.put("/api/profile/preset", json={"preset_id": 999})
    assert chosen.status_code == 404


async def test_presets_need_login_and_a_search_term(api_client, make_user, login_as, cti) -> None:
    assert (await api_client.get("/api/presets")).status_code == 401
    await login_as(await make_user())
    empty = await api_client.put(
        f"/api/presets/{cti.id}", json={"target_titles": [], "profile_version": 1}
    )
    assert empty.status_code == 422


async def test_starter_presets_are_added_once_and_keep_later_edits(
    db_session, tmp_path, monkeypatch
) -> None:
    starter_file = tmp_path / "starter_presets.json"
    starters = [
        {"name": "Nursing", "target_titles": ["Nurse"]},
        {"name": "Teaching", "target_titles": ["Teacher"]},
    ]
    starter_file.write_text(json.dumps(starters), encoding="utf-8")
    monkeypatch.setattr("app.presets.starters.STARTER_FILE", starter_file)

    await add_starter_presets(db_session)
    nursing = await db_session.scalar(select(Preset).where(Preset.name == "Nursing"))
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
