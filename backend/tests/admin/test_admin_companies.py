import json
from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.admin.company_import import import_companies
from app.admin.routes import router
from app.db import engine, session_factory
from app.models import Company
from app.scrapers.base import BoardListing, ListedJob

ADMIN_ROUTES = []
for route in router.routes:
    path = route.path.replace("{company_id}", "1").replace("{run_id}", "1")
    for method in route.methods:
        ADMIN_ROUTES.append((method, f"/api{path}"))


@pytest.mark.parametrize(("method", "path"), ADMIN_ROUTES)
async def test_a_normal_user_is_refused_on_every_admin_route(
    api_client, make_user: Callable, login_as: Callable, method: str, path: str
) -> None:
    await login_as(await make_user())
    response = await api_client.request(method, path, json={})
    assert response.status_code == 403


async def test_an_admin_adds_edits_and_searches_companies(admin) -> None:
    body = {"name": "Acme", "platform": "greenhouse", "board_id": "acme"}
    created = await admin.post("/api/admin/companies", json=body)
    assert created.status_code == 201
    assert created.json()["is_active"] is True
    assert (await admin.post("/api/admin/companies", json=body)).status_code == 409
    company_id = created.json()["id"]
    edited = await admin.patch(f"/api/admin/companies/{company_id}", json={"is_active": False})
    assert edited.json()["is_active"] is False
    found = await admin.get("/api/admin/companies", params={"search": "acm", "is_active": False})
    assert [item["name"] for item in found.json()["items"]] == ["Acme"]
    assert (await admin.get("/api/admin/companies", params={"search": "%"})).json()["total"] == 0
    assert (await admin.patch("/api/admin/companies/999", json={})).status_code == 404


@pytest.mark.parametrize(
    "values",
    [
        {"platform": "workday", "board_id": "acme", "host": "localhost"},
        {"platform": "workday", "board_id": "acme", "host": "127.0.0.1"},
        {"platform": "workday", "board_id": "acme", "host": "example.com/path"},
        {"platform": "workday", "board_id": "acme", "host": "user@example.com"},
        {"platform": "workday", "board_id": "acme", "host": "intranet.local"},
        {"platform": "successfactors", "board_id": "http://careers.example.com"},
        {"platform": "successfactors", "board_id": "https://10.0.0.1"},
        {"platform": "successfactors", "board_id": "acme"},
        {"platform": "lever", "board_id": "acme", "careers_url": "javascript:alert(1)"},
    ],
)
async def test_unsafe_board_addresses_are_refused(admin, values: dict) -> None:
    response = await admin.post("/api/admin/companies", json={"name": "Acme", **values})
    assert response.status_code == 422


async def test_testing_a_company_shows_five_titles_and_saves_nothing(
    admin, use_fetcher: Callable
) -> None:
    held = []

    class Listing:
        async def list_jobs(self, board: object, http: object) -> BoardListing:
            held.append(engine.pool.checkedout())
            jobs = []
            for number in range(7):
                url = f"https://example.com/{number}"
                jobs.append(ListedJob(str(number), url, f"Title {number}"))
            return BoardListing(jobs=jobs, is_complete=True)

    use_fetcher(Listing())
    body = {"name": "Acme", "platform": "ashby", "board_id": "acme"}
    company_id = (await admin.post("/api/admin/companies", json=body)).json()["id"]
    result = (await admin.post(f"/api/admin/companies/{company_id}/test")).json()
    assert (result["jobs_found"], result["is_complete"], result["error"]) == (7, True, None)
    assert result["sample_titles"] == [f"Title {number}" for number in range(5)]
    listed = (await admin.get("/api/admin/companies")).json()["items"][0]
    assert listed["last_run"] is None
    assert held == [0]


async def test_a_shared_board_keeps_the_name_of_the_company_listed_first(tmp_path: Path) -> None:
    path = tmp_path / "slugs.json"
    entries = [
        {"name": "Owner", "ats": "ashby", "slug": "owner"},
        {"name": "Bought", "ats": "ashby", "slug": "owner"},
    ]
    path.write_text(json.dumps(entries), encoding="utf-8")
    async with session_factory() as session:
        assert await import_companies(session, path) == 1
        assert list(await session.scalars(select(Company.name))) == ["Owner"]


async def test_importing_a_company_file_twice_keeps_one_copy_and_no_notes(tmp_path: Path) -> None:
    entries = [
        {"name": "Acme", "ats": "greenhouse", "slug": "acme", "note": "private words"},
        {
            "name": "Beta",
            "ats": "workday",
            "slug": "beta/jobs",
            "host": "beta.wd1.myworkdayjobs.com",
            "humanUrl": "https://beta.example.com/careers",
        },
        {"name": "Broken", "ats": "lever", "slug": "broken", "notWorking": True},
        {"name": "Other", "ats": "sitemap", "slug": "other"},
        {"name": "Unsafe", "ats": "icims", "slug": "unsafe", "host": "127.0.0.1"},
    ]
    path = tmp_path / "slugs.json"
    path.write_text(json.dumps(entries), encoding="utf-8")
    counts = []
    for _ in range(2):
        async with session_factory() as session:
            counts.append(await import_companies(session, path))
            await session.commit()
    async with session_factory() as session:
        companies = list(await session.scalars(select(Company).order_by(Company.name)))
        total = await session.scalar(select(func.count()).select_from(Company))
    assert counts == [2, 2]
    assert total == 2
    assert [company.name for company in companies] == ["Acme", "Beta"]
    stored = [str(vars(company)) for company in companies]
    assert "private words" not in " ".join(stored)


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("PATCH", "/api/admin/companies/2147483648", {}),
        ("GET", "/api/admin/runs/2147483648", None),
        ("GET", "/api/admin/runs?page=100000000000000000000", None),
        ("POST", "/api/admin/companies", {"name": "a\x00", "platform": "lever", "board_id": "a"}),
    ],
)
async def test_unstorable_admin_requests_are_refused(admin, method, path, body) -> None:
    assert (await admin.request(method, path, json=body)).status_code == 422
