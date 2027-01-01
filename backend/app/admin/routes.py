from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.admin import companies, preset_companies, runs
from app.auth.dependencies import admin_user
from app.db import DbSession
from app.schemas import admin as schemas
from app.schemas.common import Page, PageNumber, RecordId

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin_user)])


@router.get("/companies", response_model=Page[schemas.Company])
async def list_companies(
    session: DbSession, query: Annotated[schemas.CompanyQuery, Query()]
) -> Page[schemas.Company]:
    return await companies.list_companies(session, query)


@router.post("/companies", response_model=schemas.Company, status_code=201)
async def create_company(session: DbSession, body: schemas.CompanyCreate) -> schemas.Company:
    return await companies.create_company(session, body)


@router.patch("/companies/{company_id}", response_model=schemas.Company)
async def edit_company(
    company_id: RecordId, body: schemas.CompanyPatch, session: DbSession
) -> schemas.Company:
    return await companies.edit_company(session, company_id, body)


@router.post("/companies/{company_id}/test", response_model=schemas.CompanyTestResult)
async def test_company(company_id: RecordId, session: DbSession) -> schemas.CompanyTestResult:
    return await companies.test_company(session, company_id)


@router.post("/presets/{preset_id}/companies", status_code=204)
async def change_preset_companies(
    preset_id: RecordId, body: schemas.PresetCompaniesChange, session: DbSession
) -> None:
    await preset_companies.change_preset_companies(session, preset_id, body)


@router.get("/runs", response_model=Page[schemas.Run])
async def list_runs(
    session: DbSession, page: Annotated[PageNumber, Query()] = 1
) -> Page[schemas.Run]:
    return await runs.list_runs(session, page)


@router.post("/runs", response_model=schemas.Run, status_code=201)
async def start_run(session: DbSession, body: schemas.RunStart | None = None) -> schemas.Run:
    return await runs.start_run(session, body.preset_id if body else None)


@router.get("/runs/{run_id}", response_model=schemas.RunDetail)
async def get_run(run_id: RecordId, session: DbSession) -> schemas.RunDetail:
    return await runs.get_run(session, run_id)


@router.post("/runs/{run_id}/stop", response_model=schemas.Run)
async def stop_run(run_id: RecordId, session: DbSession) -> schemas.Run:
    return await runs.stop_run(session, run_id)
