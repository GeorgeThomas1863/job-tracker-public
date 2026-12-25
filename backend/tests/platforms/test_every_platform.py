import pytest
from builders import add_company

from app.enums import Platform
from app.scrapers.registry import get_fetcher


@pytest.mark.parametrize("platform", Platform)
def test_every_platform_has_a_scraper(platform: Platform) -> None:
    assert isinstance(get_fetcher(platform).description_in_listing, bool)


@pytest.mark.parametrize("platform", Platform)
async def test_the_database_accepts_companies_of_every_platform(platform: Platform) -> None:
    assert (await add_company(platform=platform)).platform == platform
