"""Reads the token stream Taleo answers a job search with."""

import re
from collections import Counter
from itertools import pairwise
from urllib.parse import quote, unquote

from bs4 import BeautifulSoup

from app.scrapers.base import BoardError, ListedJob
from app.scrapers.platforms.requesting import PATH_SEGMENT, require_match
from app.scrapers.text import html_to_text, parse_date

NOISE = re.compile(
    r"^(?:true|false|Apply|Re-apply.*|Add to.*|Submission.*|Apply for.*)$", re.IGNORECASE
)
LOCATION = re.compile(r"^(?:USA?-)?[A-Z][A-Za-z .']+-[A-Z][A-Za-z .']")
DATE = re.compile(r"^(?:[A-Z][a-z]{2} \d{1,2}, \d{4}|\d{2}/\d{2}/\d{4})$")


def unwrap_stream(stream: str) -> str:
    if not stream.lstrip().startswith("<"):
        return stream
    response = BeautifulSoup(stream, "html.parser").find(id="response")
    return response.get_text() if response else stream


def read_reported_total(stream: str) -> int | None:
    match = re.search(r"listRequisition.nbElements!\|!(\d+)(?:!\|!|!\$!)", stream)
    return int(match[1]) if match else None


def read_token_rows(stream: str) -> list[list[str]]:
    """Each job's tokens, which start with its repeated number."""
    section = stream.split("requisitionListInterface!|!", 1)[1].split("!$!", 2)
    if len(section) < 2:
        raise BoardError("Taleo requisition token section is missing")
    tokens = section[1].split("!|!")
    ids = set()
    for token, count in Counter(tokens).items():
        if re.fullmatch(r"\d{4,}", token) and count >= 2:
            ids.add(token)
    starts = {}
    for index, token in enumerate(tokens):
        if token in ids:
            starts.setdefault(token, index)
    bounds = [*starts.values(), len(tokens)]
    return [tokens[start:end] for start, end in pairwise(bounds)]


def parse_job_tokens(tokens: list[str], base: str) -> ListedJob:
    title_token = _read_title_token(tokens)
    source_id = _read_job_number(tokens)
    posted = None
    for token in tokens:
        if DATE.fullmatch(token):
            posted = parse_date(token)
            break
    return ListedJob(
        source_id,
        posting_url(base, source_id),
        html_to_text(unquote(title_token)),
        location=_read_location(tokens, title_token),
        posted_at=posted,
    )


def posting_url(base: str, source_id: str) -> str:
    require_match(PATH_SEGMENT, source_id, "Taleo job ID")
    return f"{base}/jobdetail.ftl?job={quote(source_id, safe='')}&lang=en"


def _read_title_token(tokens: list[str]) -> str:
    """The one value a row repeats between its first two job numbers."""
    between = tokens[1 : tokens.index(tokens[0], 1)]
    titles = []
    for token, count in Counter(tokens[:20]).items():
        if count == 2 and token in between and _can_be_title(token):
            titles.append(token)
    if len(titles) != 1 or tokens.count(tokens[0]) < 3:
        raise ValueError(f"ambiguous Taleo title for requisition {tokens[0]}")
    return titles[0]


def _can_be_title(token: str) -> bool:
    return (
        len(token) >= 3
        and not token.isdigit()
        and not NOISE.fullmatch(token)
        and not token.startswith("Position available in other locations")
        and not DATE.fullmatch(token)
    )


def _read_job_number(tokens: list[str]) -> str:
    for token in tokens:
        match = re.search(r"\(Job Number\\?:\s*([^)]*)\)", unquote(token))
        if match:
            return match[1].strip()
    for token in tokens[:20]:
        if re.fullmatch(r"(?=.*[A-Z])(?=.*\d)[A-Z\d]{4,}", token):
            return token
    return tokens[0]


def _read_location(tokens: list[str], title: str) -> str | None:
    for token in tokens:
        if token != title and LOCATION.match(token) and not NOISE.fullmatch(token):
            places = []
            for place in unquote(token).split(", "):
                places.append(", ".join(reversed(place.split("-"))))
            return "; ".join(places)
    return None
