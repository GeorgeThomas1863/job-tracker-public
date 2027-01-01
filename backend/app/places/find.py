import re
from collections.abc import Iterable

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Town, ZipCode
from app.models.jobs import US_COUNTRY_CODES
from app.places.names import town_search_name
from app.places.sources import Position
from app.scrapers.locations import (
    COUNTRY_NAMES,
    COUNTRY_PREFIX,
    PART_SEPARATORS,
    PLACE_SEPARATORS,
    US_STATES,
    WORK_MODE_PHRASE,
)

STATE_CODES = {}
for code, name in US_STATES.items():
    STATE_CODES[code.casefold()] = code
    STATE_CODES[name.casefold()] = code
STATE_CODES["virgin islands"] = "VI"
US_NAMES = {"us", "usa", "united states", "united states of america"}
TRAILING_ZIP = re.compile(r"\s+(\d{5})(?:-\d{4})?$")
TownKey = tuple[str, str]
ParsedPlace = tuple[str | None, TownKey]


async def find_positions(
    session: AsyncSession, locations: Iterable[str]
) -> dict[str, list[Position]]:
    parsed = {}
    codes: set[str] = set()
    towns: set[TownKey] = set()
    for text in locations:
        parsed[text] = _parse_places(text)
        for code, town in parsed[text]:
            if code:
                codes.add(code)
            towns.add(town)
    zip_positions = await _find_zip_positions(session, codes)
    town_positions = await _find_town_positions(session, towns)
    return _collect_positions(parsed, zip_positions, town_positions)


def _parse_places(text: str) -> list[ParsedPlace]:
    places = []
    for place in PLACE_SEPARATORS.split(text):
        parsed = _parse_place(place.strip())
        if parsed:
            places.append(parsed)
    return places


async def _find_zip_positions(session: AsyncSession, codes: set[str]) -> dict[str, Position]:
    positions = {}
    if codes:
        for row in await session.scalars(select(ZipCode).where(ZipCode.code.in_(codes))):
            positions[row.code] = (row.latitude, row.longitude)
    return positions


async def _find_town_positions(
    session: AsyncSession, towns: set[TownKey]
) -> dict[TownKey, list[Position]]:
    positions: dict[TownKey, list[Position]] = {}
    if towns:
        query = select(Town).where(tuple_(Town.state, Town.search_name).in_(towns))
        for row in await session.scalars(query):
            positions.setdefault((row.state, row.search_name), []).append(
                (row.latitude, row.longitude)
            )
    return positions


def _collect_positions(
    parsed: dict[str, list[ParsedPlace]],
    zip_positions: dict[str, Position],
    town_positions: dict[TownKey, list[Position]],
) -> dict[str, list[Position]]:
    result = {}
    for text, places in parsed.items():
        positions = []
        for code, town in places:
            found = [zip_positions[code]] if code in zip_positions else town_positions.get(town, [])
            for position in found:
                if position not in positions:
                    positions.append(position)
        result[text] = positions
    return result


def _parse_place(place: str) -> ParsedPlace | None:
    place = WORK_MODE_PHRASE.sub("", place)
    prefix = COUNTRY_PREFIX.match(place)
    if prefix and prefix[1]:
        place = place[prefix.end() :]
    parts = _place_parts(place)
    if len(parts) < 2 or _has_foreign_country(parts[2:]):
        return None
    state_index = _state_index(parts)
    if state_index is None:
        return None
    town = TRAILING_ZIP.sub("", parts[1 - state_index])
    if not town or re.search(r"\d", town) or town.casefold() in US_NAMES:
        return None
    state = STATE_CODES[TRAILING_ZIP.sub("", parts[state_index]).casefold()]
    return _zip_code(place, parts[state_index], parts[1 - state_index]), (
        state,
        town_search_name(town),
    )


def _place_parts(place: str) -> list[str]:
    parts = []
    for piece in PART_SEPARATORS.split(place):
        part = piece.strip(" -")
        if part:
            parts.append(part)
    if not parts:
        return parts
    prefix = re.match(r"^([A-Za-z]{2})-(.+)$", parts[0])
    if prefix and prefix[1].casefold() in STATE_CODES:
        # Town first, so that "NY-NEW YORK" is not read as two states.
        parts[:1] = [prefix[2].strip(), prefix[1]]
    store = re.fullmatch(r"USA .+ Store \d+ (.+) ([A-Z]{2})", parts[0])
    if store:
        parts[:1] = [store[1], store[2]]
    return _drop_street(parts)


def _drop_street(parts: list[str]) -> list[str]:
    """Leaves "Raleigh, NC 27601" from "1 Main St, Suite 5, Raleigh, NC 27601"."""
    for index in range(2, len(parts)):
        if re.search(r"\d", parts[0]) and _is_state(parts[index]):
            return parts[index - 1 :]
    return parts


def _state_index(parts: list[str]) -> int | None:
    for index in (1, 0):
        if _is_state(parts[index]):
            return index
    return None


def _is_state(part: str) -> bool:
    return TRAILING_ZIP.sub("", part).casefold() in STATE_CODES


def _zip_code(*parts: str) -> str | None:
    for part in parts:
        postal = TRAILING_ZIP.search(part)
        if postal:
            return postal[1]
    return None


def _has_foreign_country(parts: list[str]) -> bool:
    for part in parts:
        country = COUNTRY_NAMES.get(TRAILING_ZIP.sub("", part).casefold())
        if country and country not in US_COUNTRY_CODES:
            return True
    return False
