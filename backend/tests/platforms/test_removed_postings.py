import json

import pytest
from fake_site import fake_site, reply

from app.enums import Platform
from app.scrapers.base import Board
from app.scrapers.registry import get_fetcher

TEXT = "Care for patients. If this position is no longer available, we will tell you."
EMBEDDED = json.dumps({"@type": "JobPosting", "title": "Nurse", "description": TEXT})
EMBEDDED_PAGE = f'<script type="application/ld+json">{EMBEDDED}</script><p>{TEXT}</p>'
CASES = [
    (Platform.jazzhr, "acme", None, "https://acme.applytojob.com/apply/Ab12/nurse"),
    (Platform.jobvite, "acme", None, "https://jobs.jobvite.com/acme/job/Ab12"),
    (Platform.avature, "https://acme.avature.net/careers", None, "/JobDetail/nurse/12"),
    (Platform.legacyicims, "acme", "careers-acme.icims.com", "/jobs/12/nurse/job"),
    (Platform.taleo, "acme/2", None, ""),
]
PLAIN_PAGES = [
    (CASES[0], f'<div id="job-description">{TEXT}</div>'),
    (CASES[1], f'<div class="jv-job-detail-description">{TEXT}</div>'),
    (CASES[2], f'<article class="article--details">{TEXT}</article>'),
]


@pytest.mark.parametrize(("case", "page"), [(case, EMBEDDED_PAGE) for case in CASES] + PLAIN_PAGES)
async def test_a_live_job_that_mentions_removal_is_not_closed(case: tuple, page: str) -> None:
    platform, board_id, host, link = case
    origin = f"https://{host}" if host else board_id
    url = link if link.startswith("https") else origin + link
    async with fake_site(lambda *args, **kwargs: reply(page)) as http:
        posting = await get_fetcher(platform).fetch_posting(
            Board(platform, board_id, host), url, "12", http
        )
    assert posting.description == TEXT
