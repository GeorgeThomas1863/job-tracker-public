import json

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting
from app.scrapers.platforms import metacareers

BOARD = Board(Platform.metacareers, "metacareers")
JOB_URL = "https://www.metacareers.com/profile/job_details/1/"
SCRIPT = "https://static.xx.fbcdn.net/rsrc.php/a.js"
QUERY = (
    '__d("CareersJobSearchResultsDataQuery_candidate_portalRelayOperation",[],'
    '(function(t,n){n.exports="42"}),null);'
)
PAGE = (
    f'<html><link rel="preload" href="{SCRIPT}" as="script">'
    '<script>["LSD",[],{"token":"abc"}]</script></html>'
)


@pytest.fixture(autouse=True)
def no_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(metacareers, "PAGE_DELAY", 0)


async def test_search_jobs_featured_ones_and_sitemap_only_ones_are_listed_once() -> None:
    listing, forms = await list_jobs([row("1"), row("2")], [row("2"), row("3")], ["1", "4"])
    assert [job.source_id for job in listing.jobs] == ["1", "2", "3", "4"]
    assert listing.is_complete
    assert forms[0]["doc_id"] == "42"
    assert forms[0]["fb_api_req_friendly_name"] == "CareersJobSearchResultsDataQuery"
    first, unsearchable = listing.jobs[0], listing.jobs[3]
    assert (first.url, first.location) == (JOB_URL, "Limaton, UK; Remote, US")
    assert (unsearchable.title, unsearchable.url) == ("", JOB_URL.replace("/1/", "/4/"))


async def test_a_bad_row_leaves_the_listing_incomplete() -> None:
    listing, _ = await list_jobs([row("1"), {"id": "2"}], [], ["1"])
    assert [job.source_id for job in listing.jobs] == ["1"]
    assert not listing.is_complete


async def test_without_the_sitemap_the_listing_is_incomplete() -> None:
    listing, _ = await list_jobs([row("1")], [], [])
    assert len(listing.jobs) == 1
    assert not listing.is_complete


@pytest.mark.parametrize("body", ["<html>Log in</html>", PAGE.replace(SCRIPT, "https://x.io/a")])
async def test_a_search_page_without_token_or_query_is_an_error(body: str) -> None:
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        with pytest.raises(BoardError):
            await metacareers.fetcher.list_jobs(BOARD, http)


async def test_a_posting_gives_the_title_text_places_and_pay() -> None:
    job = {
        "@type": "JobPosting",
        "title": "Engineer",
        "description": "Build.",
        "responsibilities": "Own services.",
        "qualifications": "Two years.",
        "jobLocation": [{"name": "Alphaton, TX"}, {"name": "Limaton, UK"}],
    }
    pay = [{"compensation_amount_minimum": "$1/year", "compensation_amount_maximum": "$2/year"}]
    posting = await fetch_posting(
        f'<script type="application/ld+json">{json.dumps(job)}</script>'
        f'<script>{{"public_compensation":{json.dumps(pay)}}}</script>'
    )
    assert posting.title == "Engineer"
    assert posting.description == (
        "Build.\n\nResponsibilities\n\nOwn services.\n\nQualifications\n\nTwo years."
    )
    assert posting.location == "Alphaton, TX; Limaton, UK"
    assert posting.salary == "$1/year - $2/year"


@pytest.mark.parametrize("status", [404, 410])
async def test_a_removed_posting_is_gone(status: int) -> None:
    with pytest.raises(JobGone):
        await fetch_posting("", status)


@pytest.mark.parametrize(("body", "status"), [("<html>Log in</html>", 200), ("", 302), ("", 403)])
async def test_a_login_wall_is_not_mistaken_for_removal(body: str, status: int) -> None:
    with pytest.raises(BoardError) as error:
        await fetch_posting(body, status)
    assert not isinstance(error.value, JobGone)


async def fetch_posting(body: str, status: int = 200) -> JobPosting:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        return await metacareers.fetcher.fetch_posting(BOARD, JOB_URL, "1", http)


async def list_jobs(
    jobs: list[dict], featured: list[dict], sitemap_ids: list[str], cut_off: bool = False
) -> tuple[BoardListing, list[dict]]:
    forms = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        if url == SCRIPT:
            return reply(QUERY)
        if url.endswith("sitemap.xml"):
            whole = sitemap(sitemap_ids)
            return reply(whole.removesuffix("</urlset>") if cut_off else whole)
        if method == "POST":
            forms.append(kwargs["data"])
            found = {"all_jobs": jobs, "featured_jobs": featured}
            return reply({"data": {"job_search_with_featured_jobs_v2": found}})
        return reply(PAGE)

    async with fake_site(answer) as http:
        return await metacareers.fetcher.list_jobs(BOARD, http), forms


def sitemap(job_ids: list[str]) -> str:
    entries = []
    for job_id in job_ids:
        entries.append(f"<url><loc>{JOB_URL.replace('/1/', f'/{job_id}/')}</loc></url>")
    return f"<urlset>{''.join(entries)}</urlset>"


def row(job_id: str) -> dict:
    return {
        "id": job_id,
        "title": "Engineer",
        "locations": ["Limaton, UK", "Remote, US"],
        "teams": ["Infrastructure"],
    }


async def test_a_row_that_is_not_an_object_does_not_fail_the_board() -> None:
    listing, _ = await list_jobs([row("1"), None], [], ["1"])
    assert [job.source_id for job in listing.jobs] == ["1"]
    assert not listing.is_complete


async def test_a_cut_off_sitemap_leaves_the_listing_incomplete() -> None:
    listing, _ = await list_jobs([row("1")], [], ["1", "4"], cut_off=True)
    assert not listing.is_complete
