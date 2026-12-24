from types import ModuleType

from app.enums import Platform
from app.scrapers.base import Fetcher
from app.scrapers.platforms import (
    ashby,
    comeet,
    greenhouse,
    icims,
    lever,
    oracle,
    successfactors,
    workday,
)

FETCHERS: dict[Platform, ModuleType] = {
    Platform.workday: workday,
    Platform.greenhouse: greenhouse,
    Platform.ashby: ashby,
    Platform.oracle: oracle,
    Platform.successfactors: successfactors,
    Platform.lever: lever,
    Platform.icims: icims,
    Platform.comeet: comeet,
}


def get_fetcher(platform: Platform | str) -> Fetcher:
    return FETCHERS[Platform(platform)].fetcher
