from collections.abc import Callable
from datetime import UTC, datetime

from builders import add_profile
from sqlalchemy import func, select

from app.db import session_factory
from app.models import Job


async def read_jobs() -> dict[str, Job]:
    async with session_factory() as session:
        jobs = await session.scalars(select(Job))
        return {job.source_id: job for job in jobs}


async def test_the_same_listing_twice_adds_no_duplicate_jobs(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", "2")
    first = await scrape()
    second = await scrape()
    assert (first.jobs_new, second.jobs_new, second.jobs_found) == (2, 0, 2)
    assert len(await read_jobs()) == 2


async def test_a_job_matching_no_profile_is_still_stored(
    fetcher, make_user: Callable, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    user = await make_user()
    await add_profile(user.id, confirmed=False, target_titles=["Nurse"])
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", title="Welder")
    await scrape()
    assert (await read_jobs())["1"].title == "Welder"


async def test_a_job_missing_from_two_complete_listings_is_closed(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("stays", "goes")
    await scrape()
    fetcher.listings["acme"] = make_listing("stays")
    await scrape()
    assert (await read_jobs())["goes"].closed_at is None
    run = await scrape()
    jobs = await read_jobs()
    assert run.jobs_closed == 1
    assert jobs["goes"].closed_at is not None
    assert jobs["stays"].closed_at is None


async def test_failed_listings_close_nothing(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1")
    await scrape()
    fetcher.listings["acme"] = RuntimeError("site down")
    await scrape()
    await scrape()
    assert (await read_jobs())["1"].closed_at is None


async def test_listings_that_cannot_prove_a_job_is_gone_count_no_miss(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", "2")
    await scrape()
    fetcher.listings["acme"] = make_listing("2")
    await scrape()
    for listing in (make_listing("2", is_complete=False), make_listing()):
        fetcher.listings["acme"] = listing
        await scrape()
    job = (await read_jobs())["1"]
    assert (job.missed_listings, job.closed_at) == (1, None)
    fetcher.listings["acme"] = make_listing("2")
    await scrape()
    assert (await read_jobs())["1"].closed_at is not None


async def test_a_returning_job_reopens_and_starts_counting_again(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    for source_ids in (("1", "2"), ("2",), ("2",)):
        fetcher.listings["acme"] = make_listing(*source_ids)
        await scrape()
    fetcher.listings["acme"] = make_listing("1", is_complete=False)
    await scrape()
    job = (await read_jobs())["1"]
    assert (job.closed_at, job.missed_listings) == (None, 0)


async def test_a_later_listing_keeps_the_description_salary_and_first_posting_date(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    first_date = datetime(2026, 1, 1, tzinfo=UTC)
    await make_company("acme")
    fetcher.listings["acme"] = make_listing(
        "1", description="<p>Build things</p>", salary="$90k", posted_at=first_date
    )
    await scrape()
    fetcher.listings["acme"] = make_listing("1", posted_at=datetime(2026, 2, 1, tzinfo=UTC))
    await scrape()
    job = (await read_jobs())["1"]
    assert (job.description, job.salary, job.posted_at) == ("Build things", "$90k", first_date)


async def test_location_text_fills_country_and_remote(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", location="Remote - US")
    await scrape()
    job = (await read_jobs())["1"]
    assert (job.country_codes, job.is_remote) == (["US"], True)


async def test_only_us_unknown_and_remote_jobs_are_saved(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    listing = make_listing("us", "unknown", "remote abroad", "both", "abroad")
    places = (
        "Alphaton, TX",
        None,
        "Remote - Germany",
        "Novemberton, NY; Limaton, UK",
        "Betaburg, Germany",
    )
    for job, place in zip(listing.jobs, places, strict=True):
        job.location = place
    fetcher.listings["acme"] = listing
    run = await scrape()
    assert set(await read_jobs()) == {"us", "unknown", "remote abroad", "both"}
    assert (run.jobs_found, run.jobs_new) == (5, 4)


async def test_a_board_with_only_jobs_abroad_saves_nothing(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", location="Betaburg, Germany")
    run = await scrape()
    assert (run.boards_failed, run.jobs_new, await read_jobs()) == (0, 0, {})


async def test_a_saved_job_that_moves_abroad_gets_its_new_country(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", location="Alphaton, TX")
    await scrape()
    fetcher.listings["acme"] = make_listing("1", location="Betaburg, Germany")
    run = await scrape()
    assert (await read_jobs())["1"].country_codes == ["DE"]
    assert run.jobs_new == 0


async def test_one_job_with_an_unsafe_link_is_left_out(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    listing = make_listing("good", "bad")
    listing.jobs[1].url = "javascript:alert(1)"
    fetcher.listings["acme"] = listing
    await scrape()
    assert list(await read_jobs()) == ["good"]


async def test_a_board_with_thousands_of_jobs_is_saved_and_closed(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    fetcher.listings["acme"] = make_listing(*(str(number) for number in range(4000)))
    first = await scrape()
    fetcher.listings["acme"] = make_listing("0")
    await scrape()
    last = await scrape()
    async with session_factory() as session:
        stored = await session.scalar(select(func.count()).select_from(Job))
    assert (first.jobs_new, last.jobs_closed, stored) == (4000, 3999, 4000)


async def test_two_misses_that_are_not_in_a_row_close_nothing(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", "2")
    await scrape()
    for listing in (
        make_listing("2"),
        make_listing("1", is_complete=False),
        make_listing("2"),
    ):
        fetcher.listings["acme"] = listing
        await scrape()
    job = (await read_jobs())["1"]
    assert (job.missed_listings, job.closed_at) == (1, None)


async def test_nul_characters_do_not_stop_a_job_from_being_saved(
    fetcher, make_company: Callable, make_listing: Callable, scrape: Callable
) -> None:
    await make_company("acme")
    fetcher.listings["acme"] = make_listing(
        "1", title="Co\x00ok", location="Alpha\x00ton", description="<p>Me\x00als</p>"
    )
    await scrape()
    job = (await read_jobs())["1"]
    assert (job.title, job.location, job.description) == ("Cook", "Alphaton", "Meals")
