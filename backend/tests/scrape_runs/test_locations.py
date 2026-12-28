import pytest

from app.scrapers.locations import infer_location


@pytest.mark.parametrize(
    ("location", "countries", "is_remote"),
    [
        (None, [], None),
        ("2 Locations", [], None),
        ("Remote", [], True),
        ("Austin, TX", ["US"], None),
        ("London, UK", ["GB"], None),
        ("London, ON", ["CA"], None),
        ("Remote - US", ["US"], True),
        ("US-Remote", ["US"], True),
        ("Toronto, ON, Canada", ["CA"], None),
        ("Toronto, Ontario", ["CA"], None),
        ("Toronto, CA", ["CA"], None),
        ("San Francisco, CA", ["US"], None),
        ("Austin, TX 78701", ["US"], None),
        ("Fresno, CA", [], None),
        ("Springfield, CA", [], None),
        ("CA", [], None),
        ("Remote, CA", [], True),
        ("Georgia", [], None),
        ("Atlanta, Georgia", ["US"], None),
        ("Tbilisi, Georgia", ["GE"], None),
        ("Atlanta, GA", ["US"], None),
        ("Indianapolis, IN", ["US"], None),
        ("Bengaluru, IN", ["IN"], None),
        ("Springfield, IN", [], None),
        ("IN", [], None),
        ("Berlin, DE", ["DE"], None),
        ("Wilmington, DE", [], None),
        ("Tel Aviv, IL", ["IL"], None),
        ("Lebanon, NH", ["US"], None),
        ("Jamaica, New York", ["JM", "US"], None),
        ("US, CA, Fresno", ["US"], None),
        ("US-CA-San Francisco", ["US"], None),
        ("New York, NY; London, United Kingdom", ["GB", "US"], None),
        ("United States or Canada", ["CA", "US"], None),
        ("Paris, FR", ["FR"], None),
        ("Hybrid - Seattle, WA", ["US"], False),
        ("Remote in Germany", ["DE"], True),
        ("Remote or Hybrid", [], None),
        ("Hybrid / Remote", [], None),
    ],
)
def test_location_text_gives_countries_and_remote(
    location: str | None, countries: list[str], is_remote: bool | None
) -> None:
    assert infer_location(location) == (countries, is_remote)
