"""Reads sitemap files."""

import gzip
import html
import re
import zlib

from app.scrapers.base import BoardError

SITEMAP_ROOT = re.compile(r"<(urlset|sitemapindex)\b")
ENTRY = re.compile(r"<(url|sitemap)>(.*?)</\1>", re.DOTALL)
LOCATION = re.compile(r"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]]+?)\s*(?:\]\]>)?\s*</loc>")
LAST_CHANGE = re.compile(r"<lastmod>\s*([^<\s]+)\s*</lastmod>")


def decode_sitemap(body: bytes, url: str) -> str:
    # A name ending in .gz does not say whether the file really is compressed.
    if body.startswith(b"\x1f\x8b"):
        try:
            body = gzip.decompress(body)
        except (OSError, EOFError, zlib.error) as error:
            raise BoardError(f"Broken compressed sitemap: {url}") from error
    return body.decode("utf-8", "replace")


def require_whole_sitemap(xml: str, url: str) -> str:
    """The root tag, urlset or sitemapindex, of a sitemap that arrived complete."""
    root = SITEMAP_ROOT.search(xml)
    if root is None or f"</{root[1]}>" not in xml:
        raise BoardError(f"Not a whole sitemap: {url}")
    return root[1]


def read_entries(xml: str) -> list[tuple[str, str]]:
    """Each listed address with the date it last changed, if the sitemap says."""
    entries = []
    for entry in ENTRY.finditer(xml):
        location = LOCATION.search(entry[2])
        if location:
            changed = LAST_CHANGE.search(entry[2])
            entries.append((html.unescape(location[1]), changed[1] if changed else ""))
    return entries
