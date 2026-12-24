import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from app.enums import Platform
from app.scrapers.base import Board, BoardError
from app.scrapers.http import HttpClient
from app.scrapers.platforms.comeet import fetcher

SAMPLE = json.loads((Path(__file__).parent / "samples" / "comeet.json").read_text(encoding="utf-8"))
BOARD = Board(Platform.comeet, "silverfort/54.007")
COMPANY_PAGE = '<script>COMPANY_DATA = {"token": "abc"};\n</script>'


async def test_comeet_position_is_listed_using_the_token_from_the_company_page() -> None:
    http = AsyncMock(spec=HttpClient)
    http.get_text.return_value = COMPANY_PAGE
    http.get_json.return_value = SAMPLE

    listing = await fetcher.list_jobs(BOARD, http)

    job = listing.jobs[0]
    assert listing.is_complete
    assert (job.source_id, job.country_codes, job.is_remote) == ("D8.678", ["GB"], True)
    assert job.description == (
        "Silverfort brings identity security everywhere.\n\nOwn a portfolio of resellers."
    )
    assert http.get_json.await_args.kwargs["params"] == {"token": "abc", "details": "true"}


@pytest.mark.parametrize("page", ["<title>Unavailable</title>", "COMPANY_DATA = {}"])
async def test_a_company_page_without_a_token_fails_the_board(page: str) -> None:
    http = AsyncMock(spec=HttpClient)
    http.get_text.return_value = page

    with pytest.raises(BoardError, match="silverfort"):
        await fetcher.list_jobs(BOARD, http)

    http.get_json.assert_not_awaited()
