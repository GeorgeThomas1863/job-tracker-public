import pytest
from curl_cffi.requests import Response
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone
from app.scrapers.platforms import workable

BOARD = Board(Platform.workable, "acme")
URL = "https://apply.workable.com/acme/j/SC1/"


@pytest.fixture(autouse=True)
def no_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(workable, "REQUEST_DELAY", 0)


async def test_tokens_list_every_country_and_keep_platform_id() -> None:
    tokens = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        token = kwargs["json"]["token"]
        tokens.append(token)
        if token is None:
            return reply({"results": [job("1")], "nextPage": "opaque-token", "total": 2})
        return reply({"results": [job("2")], "total": 2})

    async with fake_site(answer) as http:
        listing = await workable.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert tokens == [None, "opaque-token"]
    first = listing.jobs[0]
    assert first.source_id == "internal-1"
    assert first.url == URL
    assert first.country_codes == ["DE"]
    assert first.location == "Betaburg, Germany"
    assert first.is_remote is False
    assert first.posted_at.isoformat() == "2026-12-20T00:00:00+00:00"


async def test_bad_rows_are_skipped_logged_and_counted(caplog: pytest.LogCaptureFixture) -> None:
    bad = job("2")
    del bad["shortcode"]
    async with fake_site(
        lambda *args, **kwargs: reply({"results": [job("1"), bad], "total": 2})
    ) as http:
        listing = await workable.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert len(listing.jobs) == 1
    assert "shortcode" in caplog.text


async def test_repeated_tokens_stop_with_an_incomplete_listing() -> None:
    async with fake_site(
        lambda *args, **kwargs: reply({"results": [job("1")], "nextPage": "same", "total": 8})
    ) as http:
        listing = await workable.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_missing_pages_do_not_claim_completeness() -> None:
    async with fake_site(
        lambda *args, **kwargs: reply({"results": [job("1")], "total": 8})
    ) as http:
        listing = await workable.fetcher.list_jobs(BOARD, http)
    assert not listing.is_complete


async def test_posting_uses_shortcode_instead_of_internal_id() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        assert url == "https://apply.workable.com/api/v2/accounts/acme/jobs/SC1"
        return reply(
            {
                "description": "<p>Build systems.</p>",
                "requirements": "Know Python.",
                "benefits": "Paid leave.",
                "published": "2026-12-20",
            }
        )

    async with fake_site(answer) as http:
        posting = await workable.fetcher.fetch_posting(BOARD, URL, "internal-1", http)
    assert posting.description == "Build systems.\n\nKnow Python.\n\nPaid leave."
    assert posting.posted_at.year == 2026


@pytest.mark.parametrize("status", [404, 410])
async def test_removed_posting_is_gone(status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply("", status)) as http:
        with pytest.raises(JobGone):
            await workable.fetcher.fetch_posting(BOARD, URL, "internal-1", http)


@pytest.mark.parametrize(
    ("body", "status"), [("", 403), ("<html>Challenge</html>", 200), ({}, 200)]
)
async def test_blocks_are_errors_not_removals(body: str | dict, status: int) -> None:
    async with fake_site(lambda *args, **kwargs: reply(body, status)) as http:
        with pytest.raises(BoardError) as error:
            await workable.fetcher.fetch_posting(BOARD, URL, "internal-1", http)
    assert not isinstance(error.value, JobGone)


async def test_external_posting_url_is_rejected_before_request() -> None:
    async with fake_site(lambda *args, **kwargs: pytest.fail("unexpected request")) as http:
        with pytest.raises(BoardError):
            await workable.fetcher.fetch_posting(
                BOARD, "https://evil.example/acme/j/SC1", "1", http
            )


async def test_invalid_account_is_rejected_before_request() -> None:
    async with fake_site(lambda *args, **kwargs: pytest.fail("unexpected request")) as http:
        with pytest.raises(BoardError):
            await workable.fetcher.list_jobs(Board(Platform.workable, "../other"), http)


async def test_a_row_without_a_title_is_counted_as_unusable() -> None:
    bad = job("2")
    del bad["title"]
    async with fake_site(
        lambda *args, **kwargs: reply({"results": [job("1"), bad], "total": 2})
    ) as http:
        listing = await workable.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert len(listing.jobs) == 1


async def test_an_empty_board_is_not_complete() -> None:
    async with fake_site(lambda *args, **kwargs: reply({"results": [], "total": 0})) as http:
        listing = await workable.fetcher.list_jobs(BOARD, http)
    assert not listing.jobs
    assert not listing.is_complete


@pytest.mark.parametrize("middle", [[], [{"id": "bad", "title": "No shortcode"}]])
@pytest.mark.parametrize("has_total", [True, False])
async def test_a_page_without_usable_jobs_does_not_hide_later_jobs(
    middle: list, has_total: bool
) -> None:
    tokens = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        token = kwargs["json"]["token"]
        tokens.append(token)
        pages = {
            None: {"results": [job("1")], "nextPage": "middle"},
            "middle": {"results": middle, "nextPage": "last"},
            "last": {"results": [job("2")]},
        }
        data = pages[token]
        if has_total:
            data["total"] = 2 + len(middle)
        return reply(data)

    async with fake_site(answer) as http:
        listing = await workable.fetcher.list_jobs(BOARD, http)
    assert tokens == [None, "middle", "last"]
    assert [row.source_id for row in listing.jobs] == ["internal-1", "internal-2"]
    assert listing.is_complete


async def test_an_unusable_first_page_does_not_hide_later_jobs() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        if kwargs["json"]["token"] is None:
            return reply({"results": [{"title": "No link"}], "nextPage": "last", "total": 2})
        return reply({"results": [job("1")], "total": 2})

    async with fake_site(answer) as http:
        listing = await workable.fetcher.list_jobs(BOARD, http)
    assert [row.source_id for row in listing.jobs] == ["internal-1"]
    assert listing.is_complete


async def test_failure_after_an_empty_page_keeps_the_listing_incomplete() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        token = kwargs["json"]["token"]
        if token is None:
            return reply({"results": [job("1")], "nextPage": "middle"})
        if token == "middle":
            return reply({"results": [], "nextPage": "last"})
        return reply("Blocked", 403)

    async with fake_site(answer) as http:
        listing = await workable.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_repeated_empty_pages_stop_without_claiming_completeness() -> None:
    tokens = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        token = kwargs["json"]["token"]
        tokens.append(token)
        if token is None:
            return reply({"results": [job("1")], "nextPage": "middle"})
        return reply({"results": [], "nextPage": "middle"})

    async with fake_site(answer) as http:
        listing = await workable.fetcher.list_jobs(BOARD, http)
    assert tokens == [None, "middle"]
    assert len(listing.jobs) == 1
    assert not listing.is_complete


def job(number: str) -> dict:
    return {
        "id": f"internal-{number}",
        "shortcode": f"SC{number}",
        "title": "Developer",
        "department": ["Engineering"],
        "location": {"city": "Betaburg", "country": "Germany", "country_code": "DE"},
        "workplace": "hybrid",
        "published": "2026-12-20",
    }
