"""Reads Walmart's careers site, whose sitemap holds only job IDs."""

import re
from functools import partial

from app.scrapers.base import Board, BoardError, BoardListing, JobGone, JobPosting, ListedJob
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    format_salary_range,
    join_parts,
    require_description,
    with_period,
)
from app.scrapers.platforms.html_boards import read_next_page_props
from app.scrapers.platforms.listings import read_object
from app.scrapers.platforms.requesting import fetch_guarded, fetch_guarded_html, fetch_posting_page
from app.scrapers.platforms.sitemap_xml import require_whole_sitemap
from app.scrapers.text import html_to_text, parse_date

ORIGIN = "https://careers.walmart.com"
JOBS_PATH = f"{ORIGIN}/us/en/jobs/"
# Where the site sends a request for a removed job.
GONE_PATH = "/us/en/job-not-found"
JOB_LINK = re.compile(r"/us/en/jobs/(R-(\d+))")


class Fetcher:
    description_in_listing = False

    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        url = f"{ORIGIN}/sitemap.xml"
        xml = await fetch_guarded_html(http, url)
        require_whole_sitemap(xml, url)
        jobs = []
        # The sitemap gives no dates. A higher job number is a newer job.
        for source_id, _ in sorted(set(JOB_LINK.findall(xml)), key=_job_number, reverse=True):
            jobs.append(ListedJob(source_id, f"{JOBS_PATH}{source_id}", title=""))
        return BoardListing(jobs, bool(jobs))

    async def fetch_posting(
        self, board: Board, url: str, source_id: str, http: HttpClient
    ) -> JobPosting:
        if not url.startswith(JOBS_PATH):
            raise BoardError(f"Invalid Walmart posting URL: {url}")
        fetch = partial(fetch_guarded, follow_same_host=True, gone_path=GONE_PATH)
        response = await fetch_posting_page(fetch, http, url)
        return _parse_posting(response.text, board, url)


def _job_number(link: tuple[str, str]) -> int:
    return int(link[1])


def _parse_posting(page: str, board: Board, url: str) -> JobPosting:
    props = read_next_page_props(page, url, board)
    job = read_object(props.get("jobDetails"), board)
    status = (job.get("requisitionStatus") or {}).get("id")
    if status and status != "OPEN":
        raise JobGone(f"Walmart job is {status}: {url}")
    description = html_to_text(job.get("jobPostingDescription") or job.get("description"))
    return JobPosting(
        require_description(description, "Walmart", url),
        posted_at=parse_date(job.get("jobPostingStartDate")),
        location=_read_location(job.get("primaryLocation") or {}),
        salary=_read_salary(job),
        title=html_to_text(job.get("jobPostingTitle") or job.get("title")) or None,
    )


def _read_location(place: dict) -> str | None:
    # The city comes in capitals.
    city = str(place.get("city") or "").title()
    return join_parts(city, place.get("stateCode"), place.get("countryCode"))


def _read_salary(job: dict) -> str | None:
    pay = (job.get("payRange") or [{}])[0]
    low = job.get("minPay") or pay.get("min")
    high = job.get("maxPay") or pay.get("max")
    salary = format_salary_range(low, high, job.get("currencyCode"))
    return with_period(salary, job.get("payFrequency"))


fetcher = Fetcher()
