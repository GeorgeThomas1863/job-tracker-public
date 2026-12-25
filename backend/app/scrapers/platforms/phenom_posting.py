"""Reads one Phenom job page. Phenom's own boards and many sitemap ones use it."""

from app.scrapers.base import BoardError, JobPosting
from app.scrapers.platforms.fields import require_description
from app.scrapers.platforms.html_boards import read_script_object
from app.scrapers.text import html_to_text, optional_text, parse_date

STATE_MARKER = r"\bphApp\.ddo\s*=\s*"


def read_phenom_posting(page: str, url: str) -> JobPosting:
    state = read_script_object(page, STATE_MARKER, url)
    job = _read_job(state, url)
    description = html_to_text(job.get("description"))
    require_description(description, "Phenom", url)
    return JobPosting(
        description,
        parse_date(job.get("postedDate") or job.get("dateCreated")),
        read_phenom_location(job),
        _salary(job),
        title=optional_text(job.get("title")),
    )


def read_phenom_location(row: dict) -> str | None:
    return optional_text(row.get("location") or row.get("cityStateCountry"))


def _read_job(state: dict, url: str) -> dict:
    job = state
    for key in ("jobDetail", "data", "job"):
        job = job.get(key)
        if not isinstance(job, dict):
            raise BoardError(f"Phenom page without a job: {url}")
    return job


def _salary(job: dict) -> str | None:
    # A bare number: the site states no currency and no period.
    rate = optional_text(str(job.get("payRate") or ""))
    return f"Pay rate: {rate}" if rate and rate.strip("0.") else None
