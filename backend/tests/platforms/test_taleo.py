from datetime import UTC, datetime

import pytest
from curl_cffi.requests import Response
from curl_cffi.requests.exceptions import Timeout
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board, BoardError, JobGone
from app.scrapers.platforms import taleo

BOARD = Board(Platform.taleo, "acme/external")
BASE = "https://acme.taleo.net/careersection/external"
PLANT = "152041!|!Plant Helper!|!152041!|!Plant Helper!|!152041!|!152041!|!152041!|!FOS00L6!|!Missouri-Victorton!|!false!|!!|!Jul 21, 2026"
EPP = "765432!|!EPP1042!|!Senior%20Grid%20Engineer%20%26amp%3B%20Planner!|!765432!|!Senior%20Grid%20Engineer%20%26amp%3B%20Planner!|!765432!|!false!|!765432!|!Texas-El Sample!|!Jul 19, 2026"
SCHNEIDER = "652040!|!Mgr - IT Enterprise Architecture!|!652040!|!Mgr - IT Enterprise Architecture!|!652040!|!Full-time!|!USA-WISCONSIN-Sample Bay!|!false!|!Apply!|!652040!|!Submission for the position%5C: Mgr - IT Enterprise Architecture - (Job Number%5C: 263849)"


def stream(rows: list[str], total: int) -> str:
    return (
        "ftlx1!|!callback!$!requisitionListInterface!|!validateTimeZoneId!$!"
        + "!|!".join(rows)
        + f"!$!ftlerrors!|!!|!listRequisition.nbElements!|!{total}!|!"
    )


async def test_all_pages_and_tenant_column_orders_are_preserved() -> None:
    requests = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        requests.append((method, url, kwargs))
        if method == "GET":
            return reply("<html>Search</html>")
        rows = [PLANT] if len(requests) == 2 else [EPP, SCHNEIDER]
        return reply(stream(rows, 3))

    async with fake_site(answer) as http:
        listing = await taleo.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert [job.source_id for job in listing.jobs] == ["FOS00L6", "EPP1042", "263849"]
    first = listing.jobs[0]
    assert first.title == "Plant Helper"
    assert first.location == "Victorton, Missouri"
    assert first.country_codes == []
    assert first.posted_at == datetime(2026, 7, 21, tzinfo=UTC)
    assert listing.jobs[1].title == "Senior Grid Engineer & Planner"
    assert requests[-1][2]["data"]["rlPager.currentPage"] == "2"
    assert all(url.startswith(BASE) for _, url, _ in requests)


async def test_repeating_pages_stop_without_claiming_completeness() -> None:
    async with fake_site(lambda *a, **k: reply(stream([PLANT], 4))) as http:
        listing = await taleo.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_a_bad_row_is_logged_and_accounted_for(caplog: pytest.LogCaptureFixture) -> None:
    bad = "999999!|!999999!|!999999!|!false"
    async with fake_site(lambda *a, **k: reply(stream([PLANT, bad], 2))) as http:
        listing = await taleo.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert listing.is_complete
    assert "Skipped taleo acme/external" in caplog.text


@pytest.mark.parametrize(
    "body",
    [
        "<html>Checking your browser</html>",
        "<?xml version='1.0'?>",
        "152041!|!Plant Helper!|!152041",
    ],
)
async def test_unrecognized_or_truncated_answers_fail(body: str) -> None:
    async with fake_site(lambda *a, **k: reply(body)) as http:
        with pytest.raises(BoardError):
            await taleo.fetcher.list_jobs(BOARD, http)


@pytest.mark.parametrize(
    "board",
    [
        Board(Platform.taleo, "acme/../../other"),
        Board(Platform.taleo, "acme/external", "evil.example"),
        Board(Platform.taleo, "acme/external?x=1"),
    ],
)
async def test_invalid_board_identifiers_make_no_requests(board: Board) -> None:
    async with fake_site(lambda *a, **k: pytest.fail("unexpected request")) as http:
        with pytest.raises(BoardError):
            await taleo.fetcher.list_jobs(board, http)


@pytest.mark.parametrize(
    "selector",
    [
        'id="requisitionDescriptionInterface.ID1555.row1"',
        'class="job_description"',
        'id="jobdescription"',
    ],
)
async def test_posting_nested_description_is_plain_text(selector: str) -> None:
    body = f"<div {selector}><div><p>Maintain equipment.</p></div><p>Work safely.</p></div>"
    async with fake_site(lambda *a, **k: reply(body)) as http:
        posting = await taleo.fetcher.fetch_posting(BOARD, "https://evil.example", "FOS00L6", http)
    assert posting.description == "Maintain equipment.\nWork safely."


@pytest.mark.parametrize(
    ("body", "status"), [("", 404), ("", 410), ("The job is no longer available", 200)]
)
async def test_explicitly_removed_posting_is_gone(body: str, status: int) -> None:
    async with fake_site(lambda *a, **k: reply(body, status)) as http:
        with pytest.raises(JobGone):
            await taleo.fetcher.fetch_posting(BOARD, BASE, "1234", http)


@pytest.mark.parametrize(
    ("body", "status"),
    [("", 403), ("<html>Checking your browser</html>", 200), ("<html>No description</html>", 200)],
)
async def test_block_or_unknown_posting_is_not_removal(body: str, status: int) -> None:
    async with fake_site(lambda *a, **k: reply(body, status)) as http:
        with pytest.raises(BoardError) as error:
            await taleo.fetcher.fetch_posting(BOARD, BASE, "1234", http)
    assert not isinstance(error.value, JobGone)


async def test_repeated_bad_rows_cannot_inflate_the_total() -> None:
    bad = "999999!|!999999!|!999999!|!false"
    async with fake_site(lambda *a, **k: reply(stream([PLANT, bad], 3))) as http:
        listing = await taleo.fetcher.list_jobs(BOARD, http)
    assert len(listing.jobs) == 1
    assert not listing.is_complete


async def test_xhtml_pager_envelopes_preserve_jobs() -> None:
    body = '<html><td id="response">' + stream([PLANT], 1) + "</td></html>"
    async with fake_site(lambda *a, **k: reply(body)) as http:
        listing = await taleo.fetcher.list_jobs(BOARD, http)
    assert listing.is_complete
    assert listing.jobs[0].title == "Plant Helper"


async def test_encoded_history_contains_the_actual_description() -> None:
    body = '<input id="initialHistory" value="start!|!!*!%3Cp%3ELead%20the%20team.%3C/p%3E!|!!*!%3Cp%3ELead%20the%20team.%3C/p%3E!|!!*!%3Cp%3EWork%20safely.%3C/p%3E">'
    async with fake_site(lambda *a, **k: reply(body)) as http:
        posting = await taleo.fetcher.fetch_posting(BOARD, BASE, "1234", http)
    assert posting.description == "Lead the team.\n\nWork safely."


async def test_redirects_are_never_followed() -> None:
    def answer(method: str, url: str, **kwargs: object) -> Response:
        assert kwargs["allow_redirects"] is False
        return reply("", 302)

    async with fake_site(answer) as http:
        with pytest.raises(BoardError):
            await taleo.fetcher.list_jobs(BOARD, http)


async def test_a_timeout_is_a_board_error_not_a_removed_job(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.scrapers.http.RETRY_DELAYS", ())

    def answer(method: str, url: str, **kwargs: object) -> Response:
        raise Timeout("connection timed out")

    async with fake_site(answer) as http:
        with pytest.raises(BoardError) as error:
            await taleo.fetcher.fetch_posting(BOARD, BASE, "1234", http)
    assert not isinstance(error.value, JobGone)


async def test_hyphenated_titles_and_repeated_location_labels_remain_titles() -> None:
    row = PLANT.replace("Plant Helper", "Part-Time QA/QC Technician")
    row += "!|!Position available in other locations%5C: Kansas-Tapeton!|!Position available in other locations%5C: Kansas-Tapeton"
    async with fake_site(lambda *a, **k: reply(stream([row], 1))) as http:
        listing = await taleo.fetcher.list_jobs(BOARD, http)
    assert listing.jobs[0].title == "Part-Time QA/QC Technician"


async def test_a_missing_token_section_is_a_board_error() -> None:
    async with fake_site(lambda *a, **k: reply("requisitionListInterface!|!broken")) as http:
        with pytest.raises(BoardError, match="token section"):
            await taleo.fetcher.list_jobs(BOARD, http)


@pytest.mark.parametrize("history", ["", "unrelated!|!state"])
async def test_history_without_a_description_does_not_hide_a_visible_posting(history: str) -> None:
    body = (
        f'<input id="initialHistory" value="{history}">'
        '<div class="job_description"><p>Maintain equipment.</p></div>'
    )
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        posting = await taleo.fetcher.fetch_posting(BOARD, BASE, "1234", http)
    assert posting.description == "Maintain equipment."


@pytest.mark.parametrize("history", ["", "unrelated!|!state"])
async def test_history_without_a_description_does_not_hide_a_removed_posting(history: str) -> None:
    body = f'<input id="initialHistory" value="{history}"><p>The job is no longer available</p>'
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        with pytest.raises(JobGone):
            await taleo.fetcher.fetch_posting(BOARD, BASE, "1234", http)


async def test_repeated_locations_are_not_used_as_a_missing_title(
    caplog: pytest.LogCaptureFixture,
) -> None:
    bad = (
        "999999!|!!|!999999!|!!|!999999!|!999999!|!999999!|!BAD001!|!"
        "Missouri-Victorton!|!Missouri-Victorton!|!false!|!Jul 21, 2026"
    )
    async with fake_site(lambda *args, **kwargs: reply(stream([PLANT, bad], 2))) as http:
        listing = await taleo.fetcher.list_jobs(BOARD, http)
    assert [job.title for job in listing.jobs] == ["Plant Helper"]
    assert listing.is_complete
    assert "Skipped taleo acme/external" in caplog.text


async def test_repeated_locations_do_not_make_a_valid_title_ambiguous() -> None:
    row = PLANT + "!|!Missouri-Victorton"
    async with fake_site(lambda *args, **kwargs: reply(stream([row], 1))) as http:
        listing = await taleo.fetcher.list_jobs(BOARD, http)
    assert [job.title for job in listing.jobs] == ["Plant Helper"]
    assert listing.is_complete


async def test_an_unusable_page_and_an_empty_last_page_complete_a_board_without_a_total() -> None:
    bad = "999999!|!999999!|!999999!|!false"
    pages = [[PLANT], [bad], [SCHNEIDER], []]
    posted = []

    def answer(method: str, url: str, **kwargs: object) -> Response:
        if method == "GET":
            return reply("<html>Search</html>")
        rows = pages[len(posted)]
        posted.append(url)
        return reply(stream(rows, 0).split("!$!ftlerrors")[0] + "!$!ftlerrors!|!")

    async with fake_site(answer) as http:
        listing = await taleo.fetcher.list_jobs(BOARD, http)
    assert [job.source_id for job in listing.jobs] == ["FOS00L6", "263849"]
    assert listing.is_complete


async def test_a_first_page_with_no_readable_row_is_an_error() -> None:
    bad = "999999!|!999999!|!999999!|!false"
    async with fake_site(lambda *a, **k: reply(stream([bad], 5))) as http:
        with pytest.raises(BoardError, match="No usable"):
            await taleo.fetcher.list_jobs(BOARD, http)


async def test_the_page_scaffold_does_not_stand_in_for_the_encoded_description() -> None:
    body = (
        '<input id="initialHistory" value="start!|!!*!%3Cp%3ELead%20the%20team.%3C/p%3E">'
        '<div id="requisitionDescriptionInterface.ID1">Description Qualifications Job:</div>'
    )
    async with fake_site(lambda *args, **kwargs: reply(body)) as http:
        posting = await taleo.fetcher.fetch_posting(BOARD, BASE, "1234", http)
    assert posting.description == "Lead the team."
