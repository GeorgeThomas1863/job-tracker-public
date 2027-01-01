import json

import pytest

from app.scrapers.base import BoardError
from app.scrapers.platforms.embedded_job import find_embedded_job, read_embedded_posting

URL = "https://example.com/jobs/1"


def page(block: str) -> str:
    return f'<html><script  type="application/ld&#x2B;json">{block}</script></html>'


def test_an_embedded_job_gives_its_text_date_and_place() -> None:
    posting = read_embedded_posting(
        page(
            '{"@type": "JobPosting", "description": "<p>Care for <b>patients</b></p>",'
            ' "datePosted": "2026-12-01", "jobLocation": [{"address": {"addressLocality":'
            ' "Alphaton", "addressRegion": "TX", "addressCountry": {"name": "US"}}}]}'
        ),
        URL,
    )
    assert posting.description == "Care for patients"
    assert posting.posted_at.date().isoformat() == "2026-12-01"
    assert posting.location == "Alphaton, TX, US"


@pytest.mark.parametrize(
    ("places", "expected"),
    [
        ({"address": "Alphaton, TX"}, "Alphaton, TX"),
        ([{"address": "Alphaton, TX"}], "Alphaton, TX"),
        (
            [
                {"address": {"addressLocality": "Alphaton", "addressRegion": "TX"}},
                {"address": "Romeoton, NC"},
                {"address": {"addressLocality": "Foxton", "addressRegion": "NC"}},
            ],
            "Alphaton, TX; Romeoton, NC; Foxton, NC",
        ),
        ([{}, {"address": "Romeoton, NC"}], "Romeoton, NC"),
        ([], None),
        (None, None),
    ],
)
def test_an_embedded_job_keeps_every_place(places: object, expected: str | None) -> None:
    block = json.dumps({"@type": "JobPosting", "description": "Care.", "jobLocation": places})
    assert read_embedded_posting(page(block), URL).location == expected


@pytest.mark.parametrize(
    "block",
    [
        '{"@graph": [{"@type": "Organization"}, {"@type": "JobPosting", "title": "Nurse"}]}',
        '[{"@type": "JobPosting", "title": "Nurse"}]',
        '{"@type": "JobPosting", "title": "Nurse", "note": "line\none"}',
        '{"@type": "JobPosting", "title": "Nurse", "note": "Directory\\Entra"}',
    ],
)
def test_an_embedded_job_is_found_in_every_shape_sites_use(block: str) -> None:
    assert find_embedded_job(page(block))["title"] == "Nurse"


def test_a_page_without_an_embedded_job_is_a_failure_not_an_empty_job() -> None:
    with pytest.raises(BoardError):
        read_embedded_posting("<html>Sorry</html>", URL)


@pytest.mark.parametrize(
    ("pay", "salary"),
    [
        (
            '{"currency": "USD", "value": {"minValue": 9, "maxValue": 11, "unitText": "YEAR"}}',
            "$9 - $11 USD (YEAR)",
        ),
        (
            '{"currency": "USD", "value": {"value": 30, "unitText": "HOUR"}}',
            "$30 USD (HOUR)",
        ),
        ('{"currency": "USD", "value": "Competitive"}', None),
    ],
)
def test_an_embedded_job_gives_its_pay(pay: str, salary: str | None) -> None:
    block = f'{{"@type": "JobPosting", "description": "Care.", "baseSalary": {pay}}}'
    assert read_embedded_posting(page(block), URL).salary == salary
