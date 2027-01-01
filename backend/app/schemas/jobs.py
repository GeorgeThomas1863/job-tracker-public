from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from app.enums import JobStatus
from app.matching.scoring import MAX_SCORE, points_field
from app.schemas.common import PageNumber, Schema, require_values

Score = Annotated[int, Field(ge=0, le=MAX_SCORE)]
Notes = Annotated[str, Field(max_length=20_000)]


class CategoryPoints(Schema):
    role_fit: int = points_field("role_fit")
    salary: int | None = points_field("salary", default=None)
    company: int | None = points_field("company", default=None)
    location: int | None = points_field("location", default=None)
    seniority: int | None = points_field("seniority", default=None)


class JobListItem(Schema):
    id: int
    url: str
    title: str
    company_name: str
    location: str | None
    distance_miles: int | None
    is_remote: bool | None
    salary: str | None
    posted_at: datetime | None
    first_seen_at: datetime
    score: Score | None
    category_points: CategoryPoints | None
    status: JobStatus | None
    is_closed: bool
    is_hidden: bool
    notes: str


class JobDetail(JobListItem):
    department: str | None
    description: str | None
    summary: str | None
    green_flags: list[str]
    red_flags: list[str]
    quick_score: Score | None
    quick_reason: str | None
    graded_at: datetime | None
    applied_on: date | None


class JobQuery(Schema):
    search: str | None = None
    status: JobStatus | None = None
    active_only: bool = False
    min_score: Score = 20
    remote_only: bool = False
    posted_within_days: int | None = Field(default=None, ge=1, le=365)
    show_closed: bool = False
    show_hidden: bool = False
    sort: Literal["score", "title", "company", "location", "salary", "posted", "status"] = "score"
    direction: Literal["asc", "desc"] = "desc"
    page: PageNumber = 1


class JobPatch(Schema):
    status: JobStatus | None = None
    applied_on: date | None = None
    notes: Notes | None = None
    is_hidden: bool | None = None
    local_date: date | None = None

    @model_validator(mode="after")
    def require_nonnull_values(self) -> Self:
        require_values(self, "notes", "is_hidden")
        return self


class MatchProgress(Schema):
    """Counts cover only the jobs of the latest scoring run."""

    started_at: datetime
    finished_at: datetime | None
    total: int
    checked: int
    graded: int
    rejected: int
    failed: int


class JobSummary(Schema):
    total_scored: int
    active_applications: int
    waiting: int
    is_matching: bool
    run: MatchProgress | None
