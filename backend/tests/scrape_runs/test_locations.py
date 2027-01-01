import pytest

from app.scrapers.locations import infer_location


@pytest.mark.parametrize(
    ("location", "countries", "is_remote"),
    [
        (None, [], None),
        ("2 Locations", [], None),
        ("Remote", [], True),
        ("Alphaton, TX", ["US"], None),
        ("Limaton, UK", ["GB"], None),
        ("Limaton, ON", ["CA"], None),
        ("Remote - US", ["US"], True),
        ("US-Remote", ["US"], True),
        ("Toronto, ON, Canada", ["CA"], None),
        ("Toronto, Ontario", ["CA"], None),
        ("Toronto, CA", ["CA"], None),
        ("San Francisco, CA", ["US"], None),
        ("Alphaton, TX 00011", ["US"], None),
        ("Sampleton, CA", [], None),
        ("Testfield, CA", [], None),
        ("CA", [], None),
        ("Remote, CA", [], True),
        ("Georgia", [], None),
        ("Atlanta, Georgia", ["US"], None),
        ("Tbilisi, Georgia", ["GE"], None),
        ("Atlanta, GA", ["US"], None),
        ("Indianapolis, IN", ["US"], None),
        ("Bengaluru, IN", ["IN"], None),
        ("Testfield, IN", [], None),
        ("IN", [], None),
        ("Berlin, DE", ["DE"], None),
        ("Testville, DE", [], None),
        ("Tel Aviv, IL", ["IL"], None),
        ("Lebanon, NH", ["US"], None),
        ("Jamaica, New York", ["JM", "US"], None),
        ("US, CA, Sampleton", ["US"], None),
        ("US-CA-San Francisco", ["US"], None),
        ("Novemberton, NY; Limaton, United Kingdom", ["GB", "US"], None),
        ("United States or Canada", ["CA", "US"], None),
        ("Papaville, FR", ["FR"], None),
        ("Hybrid - Sampleton, WA", ["US"], False),
        ("Remote in Germany", ["DE"], True),
        ("Remote or Hybrid", [], None),
        ("Hybrid / Remote", [], None),
    ],
)
def test_location_text_gives_countries_and_remote(
    location: str | None, countries: list[str], is_remote: bool | None
) -> None:
    assert infer_location(location) == (countries, is_remote)
