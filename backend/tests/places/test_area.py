import asyncio

import pytest
from alembic import command
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError

from app.cli import migration_config
from app.enums import DescriptionState, Platform
from app.models import Company, Job, JobPlace, Preset, Profile, Town, ZipCode
from app.places.area import (
    SearchArea,
    find_search_area,
    is_in_area,
    nearest_miles,
    require_known_zip,
)
from app.places.find import find_positions
from app.places.load import replace_places
from app.places.names import town_search_name
from app.places.sources import PlaceData


async def test_ac1_live_formats_zip_priority_and_multiple_places(db_session):
    towns = [
        ("Romeoton", "NC"),
        ("Sample Pass", "TX"),
        ("Portsample", "OR"),
        ("Elmsample", "NY"),
        ("Foxton", "NC"),
        ("Saint Sample", "MO"),
        ("Sample Point", "NC"),
        ("Alphaton", "TX"),
    ]
    for name, state in towns:
        db_session.add(
            Town(
                name=name,
                search_name=town_search_name(name),
                state=state,
                latitude=10,
                longitude=-40,
            )
        )
    db_session.add(
        Town(name="Romeoton", search_name="romeoton", state="NC", latitude=11, longitude=-40)
    )
    db_session.add(ZipCode(code="00017", latitude=11.7, longitude=-41.5))
    await db_session.flush()
    texts = [
        "Romeoton, NC",
        "Sample Pass, TX 00017",
        "Portsample, OR, United States",
        "Elmsample, NY, US",
        "NC-FOXTON, 1000 SAMPLE CREEK BLVD, 2ND FL",
        "MO-ST. SAMPLE, 100 S 4TH ST",
        "North Carolina - Sample Point",
        "US-TX-Alphaton",
    ]
    result = await find_positions(db_session, texts)
    assert result[texts[0]] == [(10, -40), (11, -40)]
    assert result[texts[1]] == [(11.7, -41.5)]
    for text in texts[2:]:
        assert result[text] == [(10, -40)]
    postal_texts = ["Romeoton, NC, US 00017", "NC-FOXTON, 1000 SAMPLE CREEK BLVD 00017"]
    postal_result = await find_positions(db_session, postal_texts)
    for text in postal_texts:
        assert postal_result[text] == [(11.7, -41.5)]
    result = await find_positions(db_session, ["Romeoton, NC; Alphaton, TX | Romeoton, NC"])
    assert result["Romeoton, NC; Alphaton, TX | Romeoton, NC"] == [(10, -40), (11, -40)]


async def test_ac1_unknown_places_and_street_numbers_are_not_zip_codes(db_session):
    db_session.add(ZipCode(code="00430", latitude=1, longitude=2))
    await db_session.flush()
    texts = [
        "00023 - Sample County Dialysis",
        "OH, United States",
        "Torville, ON",
        "Sample Desert Med Ctr (1400 S Sample Rd)",
        "3 Locations",
        "00430 NW 1ST ST",
        "Alphaton, TX, Canada",
    ]
    result = await find_positions(db_session, texts)
    assert set(result) == set(texts)
    for positions in result.values():
        assert positions == []


@pytest.mark.parametrize(
    "text",
    [
        "DE-Betaburg, Germany 00018",
        "Betaburg, DE, Germany 00018",
        "Delaware - Betaburg, Germany 00018",
        "DE-Betaburg, Germany",
    ],
)
async def test_foreign_country_prevents_us_zip_and_town_matches(db_session, text):
    db_session.add(ZipCode(code="00018", latitude=12, longitude=-42))
    db_session.add(
        Town(name="Betaburg", search_name="betaburg", state="DE", latitude=13, longitude=-43)
    )
    await db_session.flush()
    assert await find_positions(db_session, [text]) == {text: []}
    assert await find_positions(db_session, ["DE-Betaburg, US 00018"]) == {
        "DE-Betaburg, US 00018": [(12, -42)]
    }


@pytest.mark.parametrize(
    "state,name",
    [
        ("PR", "Puerto Rico"),
        ("GU", "Guam"),
        ("VI", "Virgin Islands"),
        ("AS", "American Samoa"),
        ("MP", "Northern Mariana Islands"),
    ],
)
async def test_ac1_territory_names_and_codes(db_session, state, name):
    db_session.add(
        Town(name="Example", search_name="example", state=state, latitude=1, longitude=2)
    )
    await db_session.flush()
    result = await find_positions(db_session, [f"Example, {state}", f"Example, {name}"])
    assert list(result.values()) == [[(1, 2)], [(1, 2)]]


async def test_thousands_of_texts_use_two_queries(db_session):
    statements = []
    connection = await db_session.connection()

    def record(*args):
        statements.append(args[2])

    event.listen(connection.sync_connection, "before_cursor_execute", record)
    try:
        texts = []
        for index in range(3000):
            texts.append(f"Town {chr(65 + index % 26)}{'a' * (index // 26)}, NC 00013")
        result = await find_positions(db_session, texts)
    finally:
        event.remove(connection.sync_connection, "before_cursor_execute", record)
    assert len(result) == 3000
    assert len(statements) == 2


@pytest.fixture
async def company(db_session):
    company = Company(name="Hospital", platform=Platform.ashby, board_id="hospital")
    db_session.add(company)
    await db_session.flush()
    return company


async def add_job(db_session, company, source, positions=(), **values):
    job = Job(
        company_id=company.id,
        source_id=source,
        url="https://example.com/job",
        title="Nurse",
        location="Hospital building",
        description_state=DescriptionState.fetched,
        **values,
    )
    db_session.add(job)
    await db_session.flush()
    for latitude, longitude in positions:
        db_session.add(JobPlace(job_id=job.id, latitude=latitude, longitude=longitude))
    await db_session.flush()
    return job


async def passing_ids(db_session, area):
    return set(await db_session.scalars(select(Job.id).join(Company).where(is_in_area(area))))


async def test_ac2_distance_boundary_and_nearest_of_several_places(db_session, company):
    job = await add_job(db_session, company, "near", [(0, 0.3473), (0, 10)])
    assert job.id in await passing_ids(db_session, SearchArea(0, 0, 30, True))
    assert job.id not in await passing_ids(db_session, SearchArea(0, 0, 20, True))
    distance = await db_session.scalar(
        select(nearest_miles(SearchArea(0, 0, 30, True)))
        .select_from(Job)
        .join(Company)
        .where(Job.id == job.id)
    )
    assert distance == pytest.approx(24, abs=0.1)


async def test_ac3_distance_crosses_state_lines(db_session, company):
    db_session.add(ZipCode(code="00012", latitude=10.33, longitude=-40.0))
    job = await add_job(db_session, company, "other state", [(10.0, -40.2)])
    area = await find_search_area(
        db_session, Profile(zip_code="00012", radius_miles=30, include_remote=False)
    )
    assert job.id in await passing_ids(db_session, area)


async def test_ac4_remote_must_be_known_and_included(db_session, company):
    remote = await add_job(db_session, company, "remote", [(0, 10)], is_remote=True)
    await add_job(db_session, company, "unknown", [(0, 10)], is_remote=None)
    assert await passing_ids(db_session, SearchArea(0, 0, 30, True)) == {remote.id}
    assert await passing_ids(db_session, SearchArea(0, 0, 30, False)) == set()


async def test_without_remote_jobs_only_those_naming_a_nearby_town_pass(db_session, company):
    db_session.add(ZipCode(code="00001", latitude=0, longitude=0.1))
    company.home_zip = "00001"
    near = await add_job(db_session, company, "near", [(0, 0.1)], is_remote=True)
    unplaced = await add_job(db_session, company, "unplaced", is_remote=True)
    onsite = await add_job(db_session, company, "onsite", [(0, 0.1)], is_remote=False)
    unknown = await add_job(db_session, company, "unknown", [(0, 0.1)], is_remote=None)
    assert await passing_ids(db_session, SearchArea(0, 0, 30, False)) == {
        near.id,
        onsite.id,
        unknown.id,
    }
    assert await passing_ids(db_session, SearchArea(0, 0, 30, True)) == {
        near.id,
        unplaced.id,
        onsite.id,
        unknown.id,
    }


async def test_ac5_company_home_only_applies_when_no_place_is_known(db_session, company):
    unknown = await add_job(db_session, company, "unknown")
    await add_job(db_session, company, "far", [(0, 10)])
    area = SearchArea(0, 0, 30, False)
    assert await passing_ids(db_session, area) == set()
    assert (
        await db_session.scalar(
            select(nearest_miles(area)).select_from(Job).join(Company).where(Job.id == unknown.id)
        )
        is None
    )
    db_session.add(ZipCode(code="00001", latitude=0, longitude=0.1))
    company.home_zip = "00001"
    await db_session.flush()
    assert await passing_ids(db_session, area) == {unknown.id}
    distance = await db_session.scalar(
        select(nearest_miles(area)).select_from(Job).join(Company).where(Job.id == unknown.id)
    )
    assert distance == pytest.approx(6.91, abs=0.1)


async def test_vague_listing_passes_only_until_page_is_read(db_session, company):
    job = await add_job(db_session, company, "vague")
    job.location = "3 Locations"
    job.description_state = DescriptionState.pending
    await db_session.flush()
    area = SearchArea(0, 0, 30, False)
    assert await passing_ids(db_session, area) == {job.id}
    job.description_state = DescriptionState.fetched
    await db_session.flush()
    assert await passing_ids(db_session, area) == set()


async def test_search_area_disabled_or_unknown_zip(db_session):
    assert await find_search_area(db_session, Profile()) is None
    assert await find_search_area(db_session, Profile(zip_code="99999", remote_only=True)) is None
    with pytest.raises(ValueError, match="No US zip code 99999"):
        await find_search_area(db_session, Profile(zip_code="99999"))
    with pytest.raises(ValueError, match="No US zip code 99999"):
        await require_known_zip(db_session, "99999")


async def test_reload_preserves_saved_zip_updates_positions_and_clears_job_marker(
    db_session, company
):
    db_session.add_all(
        [
            ZipCode(code="00001", latitude=0, longitude=0),
            ZipCode(code="00002", latitude=1, longitude=1),
        ]
    )
    job = await add_job(db_session, company, "job")
    job.placed_location = job.location
    await db_session.commit()
    await replace_places(db_session, PlaceData({"00002": (2, 3)}, []))
    await db_session.commit()
    job_id = job.id
    db_session.expire_all()
    assert (await db_session.get(ZipCode, "00001")).latitude == 0
    assert (await db_session.get(ZipCode, "00002")).latitude == 2
    assert (await db_session.get(Job, job_id)).placed_location is None


@pytest.mark.parametrize(
    "values", [{"zip_code": "00030"}, {"radius_miles": 0}, {"radius_miles": 501}]
)
async def test_preset_distance_constraints(db_session, values):
    db_session.add(Preset(name="Invalid", **values))
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()


async def test_preset_can_require_user_zip(db_session):
    db_session.add(Preset(name="Nursing", radius_miles=30))
    await db_session.flush()


@pytest.mark.parametrize(
    "values",
    [
        {"zip_code": "00030"},
        {"radius_miles": 30},
        {"zip_code": "00030", "radius_miles": 0},
        {"zip_code": "00030", "radius_miles": 501},
    ],
)
async def test_profile_requires_both_distance_fields_and_valid_miles(db_session, make_user, values):
    user = await make_user()
    db_session.add(Profile(user_id=user.id, **values))
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()


async def test_distance_migration_downgrade_and_upgrade(database):
    await asyncio.to_thread(command.downgrade, migration_config(), "0008_places")
    await asyncio.to_thread(command.upgrade, migration_config(), "head")
