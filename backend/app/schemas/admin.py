from datetime import datetime
from typing import Annotated, Self

from pydantic import Field, model_validator

from app.enums import BoardStatus, Platform, RunStatus, RunTrigger
from app.schemas.common import MAX_INTEGER, PageNumber, Schema, require_values
from app.schemas.profile import ZipCode

PresetId = Annotated[int, Field(le=MAX_INTEGER)]


class BoardResult(Schema):
    company_id: int
    company_name: str
    status: BoardStatus
    jobs_found: int
    jobs_new: int
    jobs_closed: int
    duration_ms: int
    error: str | None
    finished_at: datetime


class Company(Schema):
    id: int
    name: str
    platform: Platform
    board_id: str
    host: str | None
    careers_url: str | None
    home_zip: ZipCode | None = None
    is_active: bool
    preset_ids: list[int]
    last_run: BoardResult | None


class CompanyCreate(Schema):
    name: str = Field(min_length=1)
    platform: Platform
    board_id: str = Field(min_length=1)
    host: str | None = None
    careers_url: str | None = None
    home_zip: ZipCode | None = None
    preset_ids: list[PresetId] = Field(default_factory=list)


class CompanyPatch(Schema):
    name: str | None = Field(default=None, min_length=1)
    platform: Platform | None = None
    board_id: str | None = Field(default=None, min_length=1)
    host: str | None = None
    careers_url: str | None = None
    home_zip: ZipCode | None = None
    is_active: bool | None = None
    preset_ids: list[PresetId] | None = None

    @model_validator(mode="after")
    def require_nonnull_values(self) -> Self:
        require_values(self, "name", "platform", "board_id", "is_active", "preset_ids")
        return self


class CompanyFilters(Schema):
    search: str | None = None
    platform: Platform | None = None
    is_active: bool | None = None


class CompanyQuery(CompanyFilters):
    preset_id: PresetId | None = None
    # False finds the companies that are not on the preset.
    on_preset: bool = True
    page: PageNumber = 1


class PresetCompaniesChange(CompanyFilters):
    """Adds every company that passes the filters to a preset, or removes them all."""

    on_preset: bool


class CompanyTestResult(Schema):
    jobs_found: int
    is_complete: bool
    sample_titles: list[str]
    error: str | None


class RunStart(Schema):
    # Left out, the run covers every company.
    preset_id: PresetId | None = None


class Run(Schema):
    id: int
    preset_id: int | None
    trigger: RunTrigger
    status: RunStatus
    started_at: datetime | None
    finished_at: datetime | None
    boards_total: int
    boards_done: int
    boards_failed: int
    jobs_found: int
    jobs_new: int
    jobs_closed: int
    error: str | None


class RunDetail(Schema):
    run: Run
    boards: list[BoardResult]
