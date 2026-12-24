from collections.abc import Callable
from datetime import timedelta

import pytest
from builders import add_match

from app.db import session_factory
from app.matching.search import passes_search, queue_new_matches
from app.models import Profile
from app.models.base import utc_now

LONG_AGO = utc_now() - timedelta(days=40)


@pytest.fixture
def search(add_seeker: Callable, matches_of: Callable) -> Callable:
    async def run(*titles: str, **fields) -> set[int]:
        user = await add_seeker(*titles, **fields)
        async with session_factory() as session:
            profile = await session.get(Profile, user.id)
            await queue_new_matches(session, profile)
            await session.commit()
        return set(await matches_of(user))

    return run


async def test_titles_and_keywords_match_parts_of_title_or_department(search, add_job) -> None:
    by_title = await add_job("Senior NURSE Practitioner")
    by_department = await add_job("Team Lead", department="Nursing")
    await add_job("Welder")

    assert await search("nurse", title_keywords=["nursing"]) == {by_title.id, by_department.id}


@pytest.mark.parametrize(
    ("term", "matching", "other"),
    [
        ("100%", "100% Remote Clerk", "1000 Clerk"),
        ("a_b", "A_B Tester", "AAB Tester"),
        ("C++", "C++ Developer", "C Developer"),
        ("back\\slash", "Back\\Slash Role", "Backslash Role"),
        ("(RN)", "Nurse (RN)", "Nurse RN"),
    ],
)
async def test_special_characters_in_a_term_are_plain_text(
    search, add_job, term: str, matching: str, other: str
) -> None:
    wanted = await add_job(matching)
    await add_job(other)

    assert await search(term) == {wanted.id}


@pytest.mark.parametrize(
    ("word", "excluded", "kept"),
    [
        ("intern", "Nurse Intern", "Internal Nurse"),
        ("C++", "Nurse C++ Systems", "Nurse C Systems"),
        (".NET", "Nurse .NET", "Nurse Network"),
        ("a.b", "Nurse A.B", "Nurse AxB"),
    ],
)
async def test_excluded_words_match_whole_words_only(
    search, add_job, word: str, excluded: str, kept: str
) -> None:
    await add_job(excluded)
    wanted = await add_job(kept)

    assert await search("nurse", excluded_title_words=[word]) == {wanted.id}


async def test_countries_keep_chosen_unknown_and_remote_jobs(search, add_job) -> None:
    chosen = await add_job(country_codes=["US", "CA"])
    unknown = await add_job(country_codes=[])
    remote = await add_job(country_codes=["DE"], is_remote=True)
    abroad = await add_job(country_codes=["DE"])

    assert await search("nurse", countries=["US"]) == {chosen.id, unknown.id, remote.id}
    assert abroad.id in await search("nurse")


async def test_remote_only_keeps_remote_and_unknown(search, add_job) -> None:
    remote = await add_job(is_remote=True)
    unknown = await add_job(is_remote=None)
    await add_job(is_remote=False)

    assert await search("nurse", remote_only=True) == {remote.id, unknown.id}


async def test_old_and_closed_jobs_are_left_out(search, add_job) -> None:
    recent = await add_job(posted_at=utc_now(), first_seen_at=LONG_AGO)
    await add_job(posted_at=LONG_AGO)
    await add_job(first_seen_at=LONG_AGO)
    await add_job(closed_at=utc_now())

    assert await search("nurse", max_posting_age_days=30) == {recent.id}


async def test_avoided_companies_match_by_whole_name(search, add_job) -> None:
    await add_job(company="Acme")
    wanted = await add_job(company="Acme Health")

    assert await search("nurse", avoided_companies=["ACME"]) == {wanted.id}


async def test_only_failed_rows_are_queued_again(add_seeker, add_job, matches_of) -> None:
    user = await add_seeker("nurse")
    jobs = {state: await add_job() for state in ("graded", "rejected", "failed")}
    for state, job in jobs.items():
        await add_match(
            user.id, job.id, match_state=state, status="applied", notes="mine", error="old"
        )
    async with session_factory() as session:
        profile = await session.get(Profile, user.id)
        profile.version = 2
        await queue_new_matches(session, profile)
        await session.commit()

    rows = await matches_of(user)
    failed = rows[jobs["failed"].id]
    assert (failed.match_state, failed.error, failed.profile_version) == ("queued", None, 2)
    assert (failed.status, failed.notes) == ("applied", "mine")
    assert rows[jobs["graded"].id].match_state == "graded"
    assert rows[jobs["rejected"].id].profile_version == 1


async def test_one_job_is_checked_against_the_current_search(add_seeker, add_job) -> None:
    user = await add_seeker("nurse")
    job = await add_job("Nurse")
    async with session_factory() as session:
        profile = await session.get(Profile, user.id)
        assert await passes_search(session, profile, job.id)
        profile.excluded_title_words = ["nurse"]
        assert not await passes_search(session, profile, job.id)
