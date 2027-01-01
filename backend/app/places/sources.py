"""Reads US zip codes from GeoNames, and towns from the Census Bureau and GeoNames.

The Census Bureau has zip codes too, but it gives the middle of their land. In empty country that
can be hundreds of miles from the town, which is the position GeoNames gives.

GeoNames data is licensed CC BY 4.0, which requires naming it as a source.
"""

import csv
import io
import re
from dataclasses import dataclass
from zipfile import ZipFile

from app.models.jobs import US_COUNTRY_CODES
from app.places.names import town_search_name
from app.scrapers.http import HttpClient

CENSUS_TOWNS_URL = (
    "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/"
    "2025_Gaz_place_national.zip"
)
GEONAMES_URL = "https://download.geonames.org/export/zip"
# The Census Bureau adds the kind of place to each name: "Dover city", "Long Neck CDP".
KIND_OF_PLACE = re.compile(
    r" (?:city and borough|city|town|village|borough|municipality|CDP|comunidad|zona urbana)$"
)

type Position = tuple[float, float]


@dataclass(frozen=True)
class NamedPlace:
    name: str
    state: str
    position: Position


@dataclass(frozen=True)
class PostalRow:
    zip_code: str
    place: NamedPlace


@dataclass(frozen=True)
class PlaceData:
    zip_codes: dict[str, Position]
    towns: list[NamedPlace]


async def download_places(http: HttpClient) -> PlaceData:
    census_towns = _read_census_towns(await _download_table(http, CENSUS_TOWNS_URL))
    postal_rows = []
    for country in US_COUNTRY_CODES:
        table = await _download_table(http, f"{GEONAMES_URL}/{country}.zip", f"{country}.txt")
        postal_rows.extend(_read_postal_rows(table, country))
    return PlaceData(_index_zip_codes(postal_rows), _merge_towns(census_towns, postal_rows))


async def _download_table(http: HttpClient, url: str, member: str | None = None) -> str:
    """The text of one file in a zip archive. Without a name, the archive's only file."""
    response = await http.request("GET", url)
    with ZipFile(io.BytesIO(response.content)) as archive:
        return archive.read(member or archive.namelist()[0]).decode("utf-8-sig")


def _read_census_towns(table: str) -> list[NamedPlace]:
    towns = []
    for row in csv.DictReader(io.StringIO(table), delimiter="|"):
        name = KIND_OF_PLACE.sub("", row["NAME"].removesuffix(" (balance)"))
        position = float(row["INTPTLAT"]), float(row["INTPTLONG"])
        towns.append(NamedPlace(name, row["USPS"], position))
    return towns


def _read_postal_rows(table: str, country: str) -> list[PostalRow]:
    rows = []
    for line in table.splitlines():
        fields = line.split("\t")
        # A territory's file puts a town or a number where the US file has the state.
        state = fields[4] if country == "US" else country
        # Only military addresses have no state, and most of those are abroad.
        if state:
            position = float(fields[9]), float(fields[10])
            rows.append(PostalRow(fields[1], NamedPlace(fields[2], state, position)))
    return rows


def _index_zip_codes(postal_rows: list[PostalRow]) -> dict[str, Position]:
    positions = {}
    for row in postal_rows:
        positions[row.zip_code] = row.place.position
    return positions


def _merge_towns(census_towns: list[NamedPlace], postal_rows: list[PostalRow]) -> list[NamedPlace]:
    """Adds the names only the post office uses, such as Brooklyn, at each of their zip codes."""
    known = set()
    for town in census_towns:
        known.add(_town_key(town))
    towns = list(census_towns)
    for row in postal_rows:
        if _town_key(row.place) not in known:
            towns.append(row.place)
    return towns


def _town_key(town: NamedPlace) -> tuple[str, str]:
    return town.state, town_search_name(town.name)
