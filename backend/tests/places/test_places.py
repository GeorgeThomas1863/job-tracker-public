import io
from types import SimpleNamespace
from zipfile import ZipFile

import pytest
from sqlalchemy import func, select

from app.models import Town, ZipCode
from app.places import load
from app.places.names import town_search_name
from app.places.sources import PlaceData, download_places

CENSUS_TOWNS = (
    "USPS|NAME|INTPTLAT|INTPTLONG\n"
    "AK|Sampleton municipality|11.17|-41.27\n"
    "DE|Testford city (balance)|12.91|-42.43\n"
    "NV|Sample City|13.15|-43.74\n"
    "PR|Ejempló zona urbana|14.38|-44.16\n"
)


def postal_line(code: str, town: str, state: str, latitude: str, longitude: str) -> str:
    return f"XX\t{code}\t{town}\t\t{state}\t\t\t\t\t{latitude}\t{longitude}\t1"


POSTAL_TABLES = {
    "US": [
        postal_line("00024", "Sampleton", "AK", "11.19", "-41.89"),
        postal_line("00025", "Sampleton", "AK", "11.2", "-41.9"),
        postal_line("00026", "Postalton", "NY", "15.69", "-45.99"),
        postal_line("00027", "APO AE", "", "16.4", "8.6"),
    ],
    "PR": [postal_line("00028", "Ejemplo", "021", "14.3", "-44.1")],
    "GU": [postal_line("00029", "Guamton", "66", "17.4", "-47.7")],
}


class FakeSources:
    async def request(self, method: str, url: str) -> SimpleNamespace:
        name = url.rsplit("/", 1)[1].removesuffix(".zip")
        content = io.BytesIO()
        with ZipFile(content, "w") as archive:
            if "Gaz" in name:
                archive.writestr(f"{name}.txt", CENSUS_TOWNS)
            else:
                archive.writestr("readme.txt", "not the data")
                archive.writestr(f"{name}.txt", "\n".join(POSTAL_TABLES.get(name, [])))
        return SimpleNamespace(content=content.getvalue())


@pytest.fixture
async def places() -> PlaceData:
    return await download_places(FakeSources())


def positions_of(places: PlaceData, name: str, state: str) -> list[tuple[float, float]]:
    return [town.position for town in places.towns if (town.name, town.state) == (name, state)]


async def test_each_zip_code_has_its_position(places):
    assert places.zip_codes["00024"] == (11.19, -41.89)
    assert places.zip_codes["00025"] == (11.2, -41.9)


async def test_military_addresses_abroad_are_left_out(places):
    assert "00027" not in places.zip_codes


async def test_towns_lose_the_census_kind_of_place(places):
    assert positions_of(places, "Testford", "DE") == [(12.91, -42.43)]
    assert positions_of(places, "Sample City", "NV") == [(13.15, -43.74)]


async def test_towns_only_the_post_office_names_are_added_at_their_zip_code(places):
    assert positions_of(places, "Postalton", "NY") == [(15.69, -45.99)]
    assert positions_of(places, "Sampleton", "AK") == [(11.17, -41.27)]


async def test_territories_are_their_own_state(places):
    assert positions_of(places, "Guamton", "GU") == [(17.4, -47.7)]
    assert positions_of(places, "Ejempló", "PR") == [(14.38, -44.16)]
    assert positions_of(places, "Ejemplo", "PR") == []


@pytest.mark.parametrize(
    ("written", "stored"),
    [
        ("ST. SAMPLE", "Saint Sample"),
        ("Ft Sample", "Fort Sample"),
        ("TEST TOWN", "Test-Town"),
        ("Ejemplo", "Ejempló"),
        ("O'Sample", "OSample"),
    ],
)
def test_the_ways_sites_write_a_town_match(written, stored):
    assert town_search_name(written) == town_search_name(stored)


async def test_loading_again_replaces_the_places(places, db_session):
    for _ in range(2):
        await load.replace_places(db_session, places)
        await db_session.commit()
    assert await db_session.scalar(select(func.count()).select_from(ZipCode)) == 5
    assert await db_session.scalar(select(func.count()).select_from(Town)) == 6


async def test_a_short_download_keeps_the_stored_places(places, db_session, monkeypatch):
    await load.replace_places(db_session, places)
    await db_session.commit()

    async def download_a_part(http: object) -> PlaceData:
        return PlaceData({}, [])

    monkeypatch.setattr(load, "download_places", download_a_part)
    with pytest.raises(ValueError, match="cut short"):
        await load.load_places(db_session)
    assert await db_session.scalar(select(func.count()).select_from(ZipCode)) == 5
