from sqlalchemy import delete, insert, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.jobs import Job
from app.models.places import Town, ZipCode
from app.places.names import town_search_name
from app.places.sources import PlaceData, download_places
from app.scrapers.http import HttpClient

# The sources held about 41,000 zip codes and 32,000 towns in December 2026.
MIN_ZIP_CODES = 40_000
MIN_TOWNS = 30_000


async def load_places(session: AsyncSession) -> PlaceData:
    """Updates stored zip codes and replaces towns with a fresh download."""
    async with HttpClient() as http:
        places = await download_places(http)
    _require_whole_country(places)
    await replace_places(session, places)
    return places


def _require_whole_country(places: PlaceData) -> None:
    zip_codes, towns = len(places.zip_codes), len(places.towns)
    if zip_codes < MIN_ZIP_CODES or towns < MIN_TOWNS:
        raise ValueError(
            f"The download is cut short: {zip_codes} zip codes and {towns} towns. "
            "The stored places were left alone."
        )


async def replace_places(session: AsyncSession, places: PlaceData) -> None:
    await session.execute(delete(Town))
    statement = pg_insert(ZipCode)
    statement = statement.on_conflict_do_update(
        index_elements=[ZipCode.code],
        set_={"latitude": statement.excluded.latitude, "longitude": statement.excluded.longitude},
    )
    if places.zip_codes:
        await session.execute(statement, _zip_code_rows(places))
    if places.towns:
        await session.execute(insert(Town), _town_rows(places))
    await session.execute(update(Job).values(placed_location=None))


def _zip_code_rows(places: PlaceData) -> list[dict]:
    rows = []
    for code, (latitude, longitude) in places.zip_codes.items():
        rows.append({"code": code, "latitude": latitude, "longitude": longitude})
    return rows


def _town_rows(places: PlaceData) -> list[dict]:
    rows = []
    for town in places.towns:
        latitude, longitude = town.position
        rows.append(
            {
                "name": town.name,
                "search_name": town_search_name(town.name),
                "state": town.state,
                "latitude": latitude,
                "longitude": longitude,
            }
        )
    return rows
