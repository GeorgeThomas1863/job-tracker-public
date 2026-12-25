"""Reads one BrassRing job page, and the hidden fields BrassRing pages share."""

import json
import re

from bs4 import BeautifulSoup

from app.scrapers.base import BoardError, JobGone, JobPosting
from app.scrapers.platforms.embedded_job import find_embedded_job
from app.scrapers.platforms.fields import (
    format_salary_range,
    require_description,
    salary_from_text,
)
from app.scrapers.text import html_to_text, parse_date

MIN_PAY_LABEL = re.compile(r"(?:salary|pay)\b.*\b(?:min|minimum|low)\b", re.IGNORECASE)
MAX_PAY_LABEL = re.compile(r"(?:salary|pay)\b.*\b(?:max|maximum|high)\b", re.IGNORECASE)


def parse_posting(html: str, url: str, source_id: str) -> JobPosting:
    preload = read_hidden_json(BeautifulSoup(html, "html.parser"), "preLoadJSON", url)
    details = preload.get("Jobdetails")
    if details is None:
        _raise_for_missing_details(preload, url, source_id)
    answers = _read_labelled_answers(details.get("JobDetailQuestions") or [])
    description = "\n".join(f"{label}: {value}" if label else value for label, value in answers)
    require_description(description, "BrassRing", url)
    embedded = find_embedded_job(preload.get("googlejobsMappingfielddataJson") or "")
    return JobPosting(
        description,
        posted_at=parse_date(embedded.get("datePosted")) if embedded else None,
        salary=_read_salary(answers) or salary_from_text(description),
    )


def _raise_for_missing_details(preload: dict, url: str, source_id: str) -> None:
    """The site shows "expired or already filled" when it echoes the job ID without details."""
    echoes_job = "Jobdetails" in preload and str(preload.get("JobId")) == source_id
    if echoes_job and preload.get("SolarErrorOccurred") != "True":
        raise JobGone(f"Posting is no longer available: {url}")
    raise BoardError(f"BrassRing sent no job details: {url}")


def _read_labelled_answers(questions: list[dict]) -> list[tuple[str, str]]:
    """The fields of the posting's body. Those without a label repeat the header."""
    answers = []
    for question in questions:
        value = html_to_text(question.get("AnswerValue"))
        if question.get("QuestionName") and value:
            answers.append((html_to_text(question["QuestionName"]), value))
    return answers


def _read_salary(answers: list[tuple[str, str]]) -> str | None:
    low = _read_amount(answers, MIN_PAY_LABEL)
    high = _read_amount(answers, MAX_PAY_LABEL)
    return format_salary_range(low, high)


def _read_amount(answers: list[tuple[str, str]], wanted: re.Pattern) -> str | None:
    for label, value in answers:
        amount = re.sub(r"[$,\s]", "", value)
        if wanted.search(label) and re.fullmatch(r"\d+(?:\.\d+)?", amount):
            return amount
    return None


def read_input(soup: BeautifulSoup, attributes: dict[str, str], url: str) -> str:
    element = soup.find("input", attrs=attributes)
    if element is None or not element.get("value"):
        raise BoardError(f"BrassRing page lacks {attributes} (blocked or changed): {url}")
    return str(element["value"])


def read_hidden_json(soup: BeautifulSoup, element_id: str, url: str) -> dict:
    value = read_input(soup, {"id": element_id}, url)
    try:
        data = json.loads(value)
    except ValueError as error:
        raise BoardError(f"BrassRing {element_id} is not JSON: {url}") from error
    if not isinstance(data, dict):
        raise BoardError(f"BrassRing {element_id} is not an object: {url}")
    return data
