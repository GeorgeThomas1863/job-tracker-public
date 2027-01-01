import re

import pycountry

# Sites such as Workday list "3 Locations" instead of naming them.
VAGUE_LOCATION = r"^\s*\d+\s+locations?\s*$"

PLACE_SEPARATORS = re.compile(r"[;|/•]| or ")
PART_SEPARATORS = re.compile(r"[,()\[\]:]|\s+[-–—]\s+")
# Shapes such as "US-TX-Austin", "IN-KA-Bangalore" and "US-Remote" start with the country.
COUNTRY_PREFIX = re.compile(r"^\s*(?:(US)A?-|([A-Z]{2})-[A-Z]{2}\b)")
ZIP_CODE = re.compile(r"\s+\d{5}(?:-\d{4})?$")
REMOTE_WORDS = re.compile(r"\bremote\b", re.IGNORECASE)
OFFICE_WORDS = re.compile(r"\b(?:hybrid|on[- ]?site|in[- ]office)\b", re.IGNORECASE)
WORK_MODE_PHRASE = re.compile(
    rf"(?:\bfully\s+)?(?:{REMOTE_WORDS.pattern}|{OFFICE_WORDS.pattern})(?:\s+in\b)?",
    re.IGNORECASE,
)
# State codes that job sites also use as country codes: Canada, India and Germany.
CONTESTED_CODES = {"CA", "IN", "DE"}
# Only used to settle a code or name that could mean two countries.
CITY_COUNTRIES = {
    "atlanta": "US",
    "cupertino": "US",
    "indianapolis": "US",
    "irvine": "US",
    "los angeles": "US",
    "menlo park": "US",
    "mountain view": "US",
    "oakland": "US",
    "palo alto": "US",
    "redwood city": "US",
    "sacramento": "US",
    "san diego": "US",
    "san francisco": "US",
    "san jose": "US",
    "san mateo": "US",
    "santa clara": "US",
    "santa monica": "US",
    "sunnyvale": "US",
    "calgary": "CA",
    "montreal": "CA",
    "ottawa": "CA",
    "toronto": "CA",
    "vancouver": "CA",
    "waterloo": "CA",
    "bangalore": "IN",
    "bengaluru": "IN",
    "gurgaon": "IN",
    "hyderabad": "IN",
    "mumbai": "IN",
    "pune": "IN",
    "berlin": "DE",
    "frankfurt": "DE",
    "hamburg": "DE",
    "munich": "DE",
    "tbilisi": "GE",
    "tel aviv": "IL",
    "buenos aires": "AR",
    "bogota": "CO",
    "bogotá": "CO",
    "jakarta": "ID",
}
COUNTRY_ALIASES = {
    "us": "US",
    "usa": "US",
    "u.s.": "US",
    "u.s.a.": "US",
    "uk": "GB",
    "u.k.": "GB",
    "england": "GB",
    "scotland": "GB",
    "wales": "GB",
    "northern ireland": "GB",
    "russia": "RU",
    "south korea": "KR",
    "turkey": "TR",
    "uae": "AE",
}


def _subdivisions(country_code: str) -> dict[str, str]:
    names = {}
    for subdivision in pycountry.subdivisions.get(country_code=country_code):
        names[subdivision.code.split("-")[1]] = subdivision.name.lower()
    return names


def _country_names() -> dict[str, str]:
    names = dict(COUNTRY_ALIASES)
    for country in pycountry.countries:
        for field in ("name", "official_name", "common_name"):
            if hasattr(country, field):
                names[getattr(country, field).lower()] = country.alpha_2
    # The country and the US state share this name, so it needs a city to settle it.
    del names["georgia"]
    return names


US_STATES = _subdivisions("US")
CANADIAN_PROVINCES = _subdivisions("CA")
# NL and PE are left to the Netherlands and Peru.
CANADIAN_CODES = set(CANADIAN_PROVINCES) - {"NL", "PE"}
COUNTRY_NAMES = _country_names()


def is_vague_location(location: str | None) -> bool:
    return not location or re.match(VAGUE_LOCATION, location, re.IGNORECASE) is not None


def infer_location(location: str | None) -> tuple[list[str], bool | None]:
    if not location:
        return [], None
    countries: set[str] = set()
    for place in PLACE_SEPARATORS.split(location):
        countries |= _countries_of_place(place)
    return sorted(countries), _infer_remote(location)


def _countries_of_place(place: str) -> set[str]:
    prefix = COUNTRY_PREFIX.match(place)
    if prefix:
        named = _named_country(prefix[1] or prefix[2])
        if named:
            return {named}
    parts = _split_place(place)
    trailing = _country_of_trailing_code(parts)
    if trailing:
        return {trailing}
    countries = set()
    for part in parts:
        named = _named_country(part)
        if named:
            countries.add(named)
    # Both are kept, because US towns share country names: "Jamaica, New York".
    return countries | _countries_of_regions(parts)


def _split_place(place: str) -> list[str]:
    parts = []
    for piece in PART_SEPARATORS.split(WORK_MODE_PHRASE.sub("", place)):
        part = ZIP_CODE.sub("", piece.strip(" -–—"))
        if part:
            parts.append(part)
    return parts


def _country_of_trailing_code(parts: list[str]) -> str | None:
    if len(parts) < 2:
        return None
    city, code = parts[-2].lower(), parts[-1]
    if code in CANADIAN_CODES:
        return "CA"
    if code not in US_STATES:
        return None
    known = CITY_COUNTRIES.get(city)
    if known in ("US", code):
        return known
    return None if code in CONTESTED_CODES else "US"


def _named_country(part: str) -> str | None:
    named = COUNTRY_NAMES.get(part.lower())
    if named or part in US_STATES or len(part) != 2 or not part.isupper():
        return named
    country = pycountry.countries.get(alpha_2=part)
    return country.alpha_2 if country else None


def _countries_of_regions(parts: list[str]) -> set[str]:
    countries = set()
    for index, part in enumerate(parts):
        city = parts[index - 1].lower() if index else None
        country = _country_of_region(part.lower(), city, len(parts) == 1)
        if country:
            countries.add(country)
    return countries


def _country_of_region(name: str, city: str | None, is_whole_place: bool) -> str | None:
    if name == "georgia":
        return CITY_COUNTRIES.get(city)
    if name in US_STATES.values():
        return "US"
    # A province name in the city position can be a city elsewhere: "Ontario, CA".
    if name in CANADIAN_PROVINCES.values() and (city is not None or is_whole_place):
        return "CA"
    return None


def _infer_remote(location: str) -> bool | None:
    is_remote = bool(REMOTE_WORDS.search(location))
    is_office = bool(OFFICE_WORDS.search(location))
    return None if is_remote == is_office else is_remote
