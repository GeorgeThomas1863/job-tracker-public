from app.scrapers.base import Board, BoardListing, ListedJob, ListingFetcher
from app.scrapers.http import HttpClient
from app.scrapers.platforms.fields import (
    format_salary_range,
    join_html,
    parse_country_codes,
    parse_remote,
    read_source_id,
    salary_from_text,
)
from app.scrapers.platforms.listings import build_listing
from app.scrapers.platforms.requesting import fetch_json
from app.scrapers.text import html_to_text, optional_text, parse_date


class Fetcher(ListingFetcher):
    async def list_jobs(self, board: Board, http: HttpClient) -> BoardListing:
        url = f"https://api.lever.co/v0/postings/{board.board_id}?mode=json"
        rows = await fetch_json(http, url)
        return build_listing(rows, parse_job, board)


def parse_job(job: dict) -> ListedJob:
    categories = job.get("categories") or {}
    return ListedJob(
        source_id=read_source_id(job.get("id")),
        url=job.get("hostedUrl"),
        title=html_to_text(job.get("text")),
        department=optional_text(categories.get("team")),
        location=optional_text(categories.get("location")),
        country_codes=parse_country_codes(job.get("country")),
        is_remote=parse_remote(job.get("workplaceType")),
        salary=build_salary(job),
        posted_at=parse_date(job.get("createdAt")),
        description=build_description(job),
    )


def build_salary(job: dict) -> str | None:
    pay = job.get("salaryRange") or {}
    salary = format_salary_range(pay.get("min"), pay.get("max"), pay.get("currency"))
    if not salary:
        return salary_from_text(html_to_text(read_closing_section(job)))
    interval = pay.get("interval")
    return f"{salary} ({interval})" if interval else salary


def build_description(job: dict) -> str:
    parts = [job.get("descriptionPlain") or job.get("description")]
    for section in job.get("lists") or []:
        parts.extend([section.get("text"), section.get("content")])
    parts.append(read_closing_section(job))
    return join_html(parts)


def read_closing_section(job: dict) -> str | None:
    return job.get("additionalPlain") or job.get("additional")


fetcher = Fetcher()
