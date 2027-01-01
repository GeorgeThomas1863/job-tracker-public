import json
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing
from app.scrapers.platforms import amazon

BOARD = Board(Platform.amazon, "amazon")


@pytest.fixture(autouse=True)
def no_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(amazon, "PAGE_DELAY", 0)


async def test_every_page_of_every_part_of_the_search_is_listed() -> None:
    listing, requests = await list_jobs({"aws": jobs("A", 150), "retail": jobs("R", 3)})
    assert len(listing.jobs) == 153
    assert listing.is_complete
    assert [query["offset"][0] for query in requests[1:]] == ["0", "90", "0"]


async def test_a_job_reads_its_own_fields() -> None:
    listing, _ = await list_jobs({"aws": [job("1")]})
    first = listing.jobs[0]
    assert (first.source_id, first.url) == ("1", "https://www.amazon.jobs/en/jobs/1/engineer")
    assert first.location == "Alphaton, Texas, USA; Yankeeton, Sample State, IND"
    assert first.country_codes == ["US", "IN"]
    assert first.is_remote
    assert first.salary == "70,000.00 - 90,900.00 USD annually"
    assert first.posted_at == datetime(2026, 12, 14, tzinfo=UTC)
    assert first.description.startswith("Build things.\n\nBasic qualifications\n\nTwo years.")


async def test_a_part_over_the_cap_is_split_again(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(amazon, "SEARCH_CAP", 4)
    listing, requests = await list_jobs({"aws": jobs("A", 3, "Sales") + jobs("B", 3, "Legal")})
    assert len(listing.jobs) == 6
    assert listing.is_complete
    assert requests[-1]["category[]"] == ["Legal"]


async def test_a_part_that_cannot_be_split_below_the_cap_is_incomplete(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(amazon, "SEARCH_CAP", 4)
    listing, _ = await list_jobs({"aws": jobs("A", 6)})
    assert len(listing.jobs) == 4
    assert not listing.is_complete


async def test_a_bad_row_leaves_the_listing_short_of_the_count() -> None:
    rows = jobs("A", 2)
    del rows[0]["title"]
    listing, _ = await list_jobs({"aws": rows})
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_a_page_that_fails_leaves_the_listing_incomplete() -> None:
    listing, _ = await list_jobs({"aws": jobs("A", 3), "retail": jobs("R", 3)}, broken="retail")
    assert len(listing.jobs) == 3
    assert not listing.is_complete


async def test_a_blocked_search_is_an_error() -> None:
    async with fake_site(lambda *args, **kwargs: reply("<html>no</html>", 403)) as http:
        with pytest.raises(BoardError):
            await amazon.fetcher.list_jobs(BOARD, http)


async def list_jobs(
    parts: dict[str, list[dict]], broken: str | None = None, counted_extra: int = 0
) -> tuple[BoardListing, list[dict]]:
    requests = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        query = parse_qs(urlsplit(url).query)
        requests.append(query)
        category = query.get("business_category[]", [None])[0]
        if category == broken and broken:
            return reply("", 403)
        rows = parts[category] if category else [row for part in parts.values() for row in part]
        if "category[]" in query:
            rows = [row for row in rows if row["job_category"] == query["category[]"][0]]
        offset, limit = int(query["offset"][0]), int(query["result_limit"][0])
        counted = facets(parts, rows)
        for entry in counted["business_category_facet"]:
            for name in entry:
                entry[name] += counted_extra
        return reply({"jobs": rows[offset : offset + limit], "facets": counted})

    async with fake_site(answer) as http:
        return await amazon.fetcher.list_jobs(BOARD, http), requests


def facets(parts: dict[str, list[dict]], rows: list[dict]) -> dict:
    categories: dict[str, int] = {}
    for row in rows:
        categories[row["job_category"]] = categories.get(row["job_category"], 0) + 1
    business = []
    for name, part in parts.items():
        count = sum(row in rows for row in part)
        if count:
            business.append({name: count})
    return {
        "business_category_facet": business,
        "category_facet": [{name: count} for name, count in categories.items()],
        "schedule_type_id_facet": [{"Full-Time": len(rows)}],
    }


def jobs(prefix: str, count: int, category: str = "Sales") -> list[dict]:
    result = []
    for number in range(count):
        result.append(job(f"{prefix}{number}", category))
    return result


def job(job_id: str, category: str = "Sales") -> dict:
    places = [
        {"normalizedLocation": "Alphaton, Texas, USA", "countryIso2a": "US", "type": "ONSITE"},
        {
            "normalizedLocation": "Yankeeton, Sample State, IND",
            "countryIso2a": "IN",
            "type": "VIRTUAL",
        },
    ]
    return {
        "id_icims": job_id,
        "job_path": f"/en/jobs/{job_id}/engineer",
        "title": "Engineer",
        "job_category": category,
        "locations": [json.dumps(place) for place in places],
        "posted_date": "December 14, 2026",
        "description": "Build things.",
        "basic_qualifications": "Two years.",
        "preferred_qualifications": "Curious.<br>USA, TX - 70,000.00 - 90,900.00 USD annually",
    }


async def test_parts_that_end_in_an_empty_page_do_not_stop_the_read() -> None:
    listing, requests = await list_jobs(
        {"aws": jobs("A", 2), "retail": jobs("R", 2), "ops": jobs("O", 2)}, counted_extra=89
    )
    assert len(requests) == 7
    assert len(listing.jobs) == 6
