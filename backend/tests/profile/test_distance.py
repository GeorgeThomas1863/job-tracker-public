from datetime import datetime
from unittest.mock import AsyncMock

import pytest
from builders import add_profile, save

from app.models import Preset, Profile, ZipCode
from app.presets.starters import StarterPreset


@pytest.fixture
async def distance_user(make_user, login_as, monkeypatch):
    user = await make_user()
    await login_as(user)
    queue = AsyncMock()
    monkeypatch.setattr("app.profile.service.defer_match", queue)
    for code in ("00011", "00012"):
        await save(ZipCode(code=code, latitude=10, longitude=-40))
    return user, queue


async def test_distance_can_be_saved_before_confirmation(api_client, distance_user):
    user, queue = distance_user
    fields = {"zip_code": "00011", "radius_miles": 25, "include_remote": False}
    response = await api_client.put("/api/profile/distance", json=fields)
    assert response.status_code == 200
    body = response.json()
    for name, value in fields.items():
        assert body[name] == value
    assert body["confirmed_at"] is None
    assert body["version"] == 1
    assert body["preset_id"] is None
    queue.assert_awaited_once_with(user.id)
    saved = (await api_client.get("/api/profile")).json()
    for name, value in fields.items():
        assert saved[name] == value


@pytest.mark.parametrize(
    "fields",
    [
        {"zip_code": "99999", "radius_miles": 30},
        {"zip_code": "00011", "radius_miles": 0},
        {"zip_code": "00011", "radius_miles": 501},
        {"zip_code": "00011"},
        {"radius_miles": 30},
        {"zip_code": "1234", "radius_miles": 30},
        {"zip_code": "\uff11\uff12\uff13\uff14\uff15", "radius_miles": 30},
    ],
)
async def test_invalid_distance_is_refused_without_saving_or_scoring(
    api_client, distance_user, db_session, fields
):
    user, queue = distance_user
    response = await api_client.put("/api/profile/distance", json=fields)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    if fields.get("zip_code") == "99999":
        assert response.json()["detail"] == "No US zip code 99999"
    assert await db_session.get(Profile, user.id) is None
    queue.assert_not_awaited()


async def test_distance_save_and_clear_keep_preset_version_and_confirmation(
    api_client, distance_user
):
    _user, queue = distance_user
    preset = await save(Preset(name="Nursing", target_titles=["Nurse"]))
    original = (await api_client.put("/api/profile/preset", json={"preset_id": preset.id})).json()
    for fields in (
        {"zip_code": "00011", "radius_miles": 1, "include_remote": False},
        {"zip_code": "00012", "radius_miles": 500},
        {"zip_code": None, "radius_miles": None},
    ):
        response = await api_client.put("/api/profile/distance", json=fields)
        assert response.status_code == 200
        body = response.json()
        for name in ("preset_id", "version"):
            assert body[name] == original[name]
        assert datetime.fromisoformat(body["confirmed_at"]) == datetime.fromisoformat(
            original["confirmed_at"]
        )
        assert body["zip_code"] == fields["zip_code"]
        assert body["radius_miles"] == fields["radius_miles"]
    assert queue.await_count == 4


@pytest.mark.parametrize("existing", [False, True])
async def test_preset_needing_zip_is_refused_before_changes_or_scoring(
    api_client, distance_user, db_session, existing
):
    user, queue = distance_user
    if existing:
        await add_profile(user.id, confirmed=False, target_titles=["Teacher"])
    before = (await api_client.get("/api/profile")).json()
    preset = await save(Preset(name="Nursing", target_titles=["Nurse"], radius_miles=30))
    response = await api_client.put("/api/profile/preset", json={"preset_id": preset.id})
    assert response.status_code == 422
    assert response.json()["detail"] == "Enter your zip code first."
    assert (await api_client.get("/api/profile")).json() == before
    if not existing:
        assert await db_session.get(Profile, user.id) is None
    queue.assert_not_awaited()


async def test_preset_distance_is_a_starting_value_only(api_client, distance_user):
    preset = await save(
        Preset(
            name="Local",
            target_titles=["Nurse"],
            zip_code="00011",
            radius_miles=30,
            include_remote=False,
        )
    )
    body = (await api_client.put("/api/profile/preset", json={"preset_id": preset.id})).json()
    assert (body["zip_code"], body["radius_miles"], body["include_remote"]) == ("00011", 30, False)
    await api_client.put("/api/profile/distance", json={"zip_code": "00012", "radius_miles": 10})
    preset = await save(Preset(name="Anywhere", target_titles=["Teacher"], radius_miles=30))
    body = (await api_client.put("/api/profile/preset", json={"preset_id": preset.id})).json()
    assert (body["zip_code"], body["radius_miles"], body["include_remote"]) == ("00012", 10, True)


async def test_profile_and_preset_edits_preserve_each_users_distance(
    api_client, distance_user, make_user, login_as, db_session
):
    first, _queue = distance_user
    second = await make_user()
    preset = await save(Preset(name="Nursing", target_titles=["Nurse"], radius_miles=30))
    for user, code, radius, remote in ((first, "00011", 10, False), (second, "00012", 50, True)):
        await login_as(user)
        await api_client.put(
            "/api/profile/distance",
            json={
                "zip_code": code,
                "radius_miles": radius,
                "include_remote": remote,
            },
        )
        chosen = await api_client.put("/api/profile/preset", json={"preset_id": preset.id})
        assert chosen.status_code == 200
    edit = {
        "target_titles": ["Teacher"],
        "profile_version": chosen.json()["version"],
        "zip_code": "00011",
        "radius_miles": 1,
        "include_remote": False,
    }
    assert (await api_client.put(f"/api/presets/{preset.id}", json=edit)).status_code == 200
    for user, expected in ((first, ("00011", 10, False)), (second, ("00012", 50, True))):
        row = await db_session.get(Profile, user.id)
        assert row.target_titles == ["Teacher"]
        assert (row.zip_code, row.radius_miles, row.include_remote) == expected
    response = await api_client.put("/api/profile", json=edit)
    assert response.status_code == 200
    body = response.json()
    assert (body["zip_code"], body["radius_miles"], body["include_remote"]) == ("00012", 50, True)
    await db_session.refresh(await db_session.get(Profile, first.id))
    row = await db_session.get(Profile, first.id)
    assert (row.zip_code, row.radius_miles, row.include_remote) == ("00011", 10, False)


def test_starter_presets_accept_optional_distance_without_a_zip():
    starter = StarterPreset(
        name="Nursing", target_titles=["Nurse"], radius_miles=30, include_remote=False
    )
    assert (starter.zip_code, starter.radius_miles, starter.include_remote) == (None, 30, False)
