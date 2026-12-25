from importlib import import_module

from app.enums import Platform
from app.scrapers.base import Fetcher


def get_fetcher(platform: Platform) -> Fetcher:
    """Each platform's module carries the platform's own name."""
    return import_module(f"app.scrapers.platforms.{platform}").fetcher
