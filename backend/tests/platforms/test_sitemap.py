import gzip

import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting
from app.scrapers.platforms.sitemap import fetcher

HOST = "https://careers.example.com"
BOARD = Board(Platform.sitemap, HOST)
RADANCY = f"{HOST}/job/mountain-view/staff-software-engineer/27595/102572085328"


def urlset(*links: str | tuple[str, str]) -> str:
    entries = []
    for link in links:
        url, changed = link if isinstance(link, tuple) else (link, "")
        date = f"<lastmod>{changed}</lastmod>" if changed else ""
        entries.append(f"<url><loc>{url}</loc>{date}</url>")
    return f"<urlset>{''.join(entries)}</urlset>"


def index(*urls: str) -> str:
    entries = "".join(f"<sitemap><loc>{url}</loc></sitemap>" for url in urls)
    return f"<sitemapindex>{entries}</sitemapindex>"


def site(pages: dict[str, str | int | bytes]):
    def answer(method: str, url: str, **kwargs: object) -> Response:
        page = pages.get(url, 404)
        if isinstance(page, int):
            return reply("", page, url)
        response = reply("", url=url)
        response.content = page if isinstance(page, bytes) else page.encode()
        return response

    return fake_site(answer)


async def list_jobs(pages: dict) -> BoardListing:
    return await fetcher.list_jobs(BOARD, site(pages))


@pytest.mark.parametrize(
    ("link", "source_id", "title"),
    [
        (RADANCY, "102572085328", "Staff Software Engineer"),
        (f"{HOST}/us/en/job/R117668/Senior-AI-Engineer", "R117668", "Senior AI Engineer"),
        (
            f"{HOST}/job/27170/process-engineer/Maxton-Georgia/sys/16534",
            "16534",
            "Process Engineer",
        ),
        (f"{HOST}/en/job/test-lead-in-irvine-ca-jid-33195", "33195", "Test Lead"),
        (f"{HOST}/en/vacancy/data-lead-bltz7i3q_en", "bltz7i3q", "Data Lead"),
        (f"{HOST}/en/jobs/280748/sales-rep/", "280748", "Sales Rep"),
        (f"{HOST}/job/Nantown-Conductor-Nantown%2C-ID-00022/1443193300/", "1443193300", ""),
        (f"{HOST}/jobs/cyber-operator-fort-belvoir-r-189799-jobs--cyber--", "189799", ""),
        (f"{HOST}/careers/jobs/1422474600/", "1422474600", ""),
        (f"{HOST}/jobs/engineer-sampleton-georgia", "engineer-sampleton-georgia", ""),
    ],
)
async def test_a_job_link_gives_its_id_and_a_title_only_when_it_stands_apart(
    link: str, source_id: str, title: str
) -> None:
    listing = await list_jobs({f"{HOST}/sitemap.xml": urlset(link, f"{HOST}/about-us")})
    [job] = listing.jobs
    assert (job.source_id, job.title, job.is_title_guessed) == (source_id, title, bool(title))


async def test_jobs_come_newest_first_and_once_in_english() -> None:
    old = (f"{HOST}/en/job/1/Cook", "2026-01-01")
    german = (f"{HOST}/de/job/2/Koch", "2026-02-01")
    english = (f"{HOST}/en/job/2/Chef", "2026-02-01")
    listing = await list_jobs({f"{HOST}/sitemap.xml": urlset(old, german, english)})
    assert [job.title for job in listing.jobs] == ["Chef", "Cook"]
    assert listing.is_complete


async def test_a_failed_part_of_an_index_leaves_the_listing_incomplete() -> None:
    pages = {
        f"{HOST}/sitemap.xml": index(f"{HOST}/a.xml", f"{HOST}/b.xml"),
        f"{HOST}/a.xml": urlset(RADANCY.replace("careers.", "www.")),
    }
    listing = await list_jobs(pages)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_a_refused_sitemap_falls_back_to_the_gz_one_compressed_or_not() -> None:
    link = f"{HOST}/job/1/Cook"
    for body in (urlset(link), gzip.compress(urlset(link).encode())):
        listing = await list_jobs({f"{HOST}/sitemap.xml": 403, f"{HOST}/sitemap.xml.gz": body})
        assert listing.is_complete
        assert listing.jobs[0].title == "Cook"


@pytest.mark.parametrize(("total", "is_complete"), [("1", True), ("2", False)])
async def test_a_sitemap_short_of_the_sites_job_count_is_incomplete(
    total: str, is_complete: bool
) -> None:
    pages = {
        f"{HOST}/sitemap.xml": urlset(RADANCY),
        f"{HOST}/search-jobs": f'<div data-total-job-results="{total}"></div>',
    }
    assert (await list_jobs(pages)).is_complete is is_complete


@pytest.mark.parametrize(
    "page", [urlset(f"{HOST}/about"), "<html><title>Just a moment...</title></html>", 500]
)
async def test_a_board_without_job_links_or_blocked_fails(
    page: str | int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.scrapers.http.RETRY_DELAYS", ())
    with pytest.raises(BoardError):
        await list_jobs({f"{HOST}/sitemap.xml": page})


async def read(page: str | int, url: str = RADANCY) -> JobPosting:
    return await fetcher.fetch_posting(BOARD, url, "1", site({url: page}))


def embedded(job: str) -> str:
    return f'<script type="application/ld+json">{{"@type": "JobPosting", {job}}}</script>'


async def test_an_embedded_job_gives_the_real_title_and_escaped_markup_is_read() -> None:
    posting = await read(embedded('"title": "Chef", "description": "&lt;p&gt;Cook&lt;/p&gt;"'))
    assert (posting.title, posting.description) == ("Chef", "Cook")


async def test_a_remote_job_names_the_countries_it_takes() -> None:
    posting = await read(
        embedded(
            '"description": "Code", "jobLocationType": "TELECOMMUTE", '
            '"applicantLocationRequirements": [{"name": "Mexico"}]'
        )
    )
    assert posting.location == "Remote, Mexico"


async def test_a_page_without_an_embedded_job_is_read_from_its_markup() -> None:
    posting = await read(
        '<h1 class="heading-style-h1">Planner</h1>'
        '<div class="content32_content"><div class="w-richtext">Plan work</div></div>'
    )
    assert (posting.title, posting.description) == ("Planner", "Plan work")


async def test_a_phenom_page_without_an_embedded_job_is_read_from_its_data() -> None:
    state = '{"jobDetail": {"data": {"job": {"title": "Buyer", "description": "Buy"}}}}'
    posting = await read(f"<script>phApp.ddo = {state};</script>")
    assert (posting.title, posting.description) == ("Buyer", "Buy")


async def test_a_removed_job_is_gone() -> None:
    with pytest.raises(JobGone):
        await read(404)


async def test_a_redirect_to_the_job_list_is_gone() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if url == RADANCY:
            response = reply("", 302, url)
            response.headers["Location"] = f"{HOST}/search-jobs"
            return response
        return reply("<title>Jobs</title>", url=url)

    with pytest.raises(JobGone):
        await fetcher.fetch_posting(BOARD, RADANCY, "1", fake_site(answer))


async def test_an_unreadable_job_page_is_a_failure_not_a_removal() -> None:
    with pytest.raises(BoardError) as raised:
        await read("<title>Jobs</title>")
    assert not isinstance(raised.value, JobGone)


async def test_a_posting_on_another_site_is_refused() -> None:
    with pytest.raises(BoardError):
        await read("", url="https://elsewhere.test/job/1/Cook")


async def test_a_cut_off_part_of_an_index_leaves_the_listing_incomplete() -> None:
    pages = {
        f"{HOST}/sitemap.xml": index(f"{HOST}/a.xml", f"{HOST}/b.xml"),
        f"{HOST}/a.xml": urlset(f"{HOST}/job/1/Cook"),
        f"{HOST}/b.xml": urlset(f"{HOST}/job/2/Chef").removesuffix("</urlset>"),
    }
    listing = await list_jobs(pages)
    assert [job.source_id for job in listing.jobs] == ["1"]
    assert not listing.is_complete


async def test_a_country_domain_is_not_taken_for_the_companys_own_site() -> None:
    board = Board(Platform.sitemap, "https://example.co.uk")
    async with fake_site(lambda *args, **kwargs: pytest.fail("requested")) as http:
        with pytest.raises(BoardError):
            await fetcher.fetch_posting(board, "https://evil.co.uk/job/1/Cook", "1", http)
