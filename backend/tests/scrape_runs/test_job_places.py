from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from app.db import session_factory
from app.models import Job, JobPlace, Town
from app.models.base import utc_now
from app.places import place_jobs
from app.scrapers.base import JobPosting
from app.scrapers.descriptions import ensure_description


@pytest.fixture
async def towns(db_session):
    for name, latitude, longitude in (("Romeoton", 10.0, -40.0), ("Foxton", 10.2, -40.3)):
        db_session.add(
            Town(
                name=name,
                search_name=name.lower(),
                state="NC",
                latitude=latitude,
                longitude=longitude,
            )
        )
    await db_session.commit()


async def test_scrape_places_jobs_and_replaces_changed_locations(
    towns, fetcher, make_company, make_listing, scrape, caplog
):
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", location="Romeoton, NC")
    await scrape()
    assert await stored_places() == ("Romeoton, NC", "Romeoton, NC", [(10.0, -40.0)])

    fetcher.listings["acme"] = make_listing("1", location="Foxton, NC")
    await scrape()
    assert await stored_places() == ("Foxton, NC", "Foxton, NC", [(10.2, -40.3)])

    fetcher.listings["acme"] = make_listing("1", location="Unknown building")
    with caplog.at_level("INFO"):
        await scrape()
    assert await stored_places() == ("Unknown building", "Unknown building", [])
    assert "1 open jobs had no known town" in caplog.text


async def test_unchanged_jobs_are_not_placed_again(
    towns, fetcher, make_company, make_listing, scrape, monkeypatch
):
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", location="Romeoton, NC")
    await scrape()
    finder = AsyncMock(wraps=place_jobs.find_positions)
    monkeypatch.setattr(place_jobs, "find_positions", finder)
    await scrape()
    finder.assert_not_called()
    assert await stored_places() == ("Romeoton, NC", "Romeoton, NC", [(10.0, -40.0)])


@pytest.mark.parametrize("vague", ["3 Locations", None, ""])
async def test_page_read_places_job_and_next_vague_listing_keeps_positions(
    towns, fetcher, make_company, make_listing, scrape, vague
):
    async def posting():
        return JobPosting("Cook meals", location="Romeoton, NC; Foxton, NC")

    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", location=vague)
    await scrape()
    fetcher.description_in_listing = False
    fetcher.posting = posting
    async with session_factory() as session:
        job_id = await session.scalar(select(Job.id))
    await ensure_description(job_id, http=None)
    expected = (
        "Romeoton, NC; Foxton, NC",
        "Romeoton, NC; Foxton, NC",
        [(10.0, -40.0), (10.2, -40.3)],
    )
    assert await stored_places() == expected
    await scrape()
    assert await stored_places() == expected


async def test_placing_batches_calls_finder_once_per_batch(
    towns, fetcher, make_company, make_listing, scrape, monkeypatch
):
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", "2", "3", location="Romeoton, NC")
    monkeypatch.setattr(place_jobs, "BATCH_SIZE", 2)
    finder = AsyncMock(wraps=place_jobs.find_positions)
    monkeypatch.setattr(place_jobs, "find_positions", finder)
    await scrape()
    assert finder.await_count == 2
    async with session_factory() as session:
        places = list(await session.scalars(select(JobPlace)))
    assert len(places) == 3


async def test_clearing_location_removes_positions_and_is_not_placed_again(
    towns, fetcher, make_company, make_listing, scrape, monkeypatch
):
    await make_company("acme")
    fetcher.listings["acme"] = make_listing("1", location="Romeoton, NC")
    await scrape()
    async with session_factory() as session:
        job = await session.scalar(select(Job))
        job.location = None
        await place_jobs.place_job(session, job.id)
        await session.commit()
        finder = AsyncMock(wraps=place_jobs.find_positions)
        monkeypatch.setattr(place_jobs, "find_positions", finder)
        await place_jobs.place_job(session, job.id)
        finder.assert_not_called()
    assert await stored_places() == (None, None, [])


async def test_board_log_counts_all_open_nonremote_jobs_with_unknown_locations(
    towns, fetcher, make_company, make_listing, scrape, caplog
):
    await make_company("acme")
    await make_company("other")
    fetcher.listings["acme"] = make_listing("1", "2", location="Unknown building")
    fetcher.listings["other"] = make_listing("other", location="Unknown building")
    await scrape()
    async with session_factory() as session:
        company_id = await session.scalar(select(Job.company_id).where(Job.source_id == "1"))
        for source_id, location, remote, closed in (
            ("remote", "Unknown building", True, False),
            ("closed", "Unknown building", False, True),
            ("empty", "", False, False),
            ("missing", None, False, False),
            ("known", "Romeoton, NC", False, False),
        ):
            session.add(
                Job(
                    company_id=company_id,
                    source_id=source_id,
                    title=source_id,
                    url=f"https://example.com/{source_id}",
                    location=location,
                    is_remote=remote,
                    closed_at=utc_now() if closed else None,
                )
            )
        await session.commit()
    fetcher.listings["acme"] = make_listing(is_complete=False)
    fetcher.listings["other"] = make_listing(is_complete=False)
    caplog.clear()
    with caplog.at_level("INFO"):
        await scrape()
    messages = []
    for record in caplog.records:
        if "no known town" in record.getMessage():
            messages.append(record.getMessage())
    assert messages.count(f"Company {company_id}: 2 open jobs had no known town") == 1
    async with session_factory() as session:
        assert len(list(await session.scalars(select(JobPlace)))) == 1


async def stored_places():
    async with session_factory() as session:
        job = await session.scalar(select(Job))
        positions = []
        for place in await session.scalars(select(JobPlace).order_by(JobPlace.latitude)):
            positions.append((place.latitude, place.longitude))
        return job.location, job.placed_location, positions
