from datetime import datetime
from typing import Annotated, Self

from pydantic import Field, field_validator, model_validator

from app.enums import SeniorityLevel
from app.models.search_fields import (
    DEFAULT_CURRENCY,
    DEFAULT_POSTING_AGE_DAYS,
    MAX_POSTING_AGE_DAYS,
    MAX_RADIUS_MILES,
    MIN_RADIUS_MILES,
)
from app.schemas.common import MAX_INTEGER, CountInt, Schema

ZipCode = Annotated[str, Field(pattern=r"^[0-9]{5}$")]
ProfileText = Annotated[str, Field(max_length=4000)]
MAX_ENTRIES = 50
MAX_ENTRY_LENGTH = 100
TEXT_LIST_FIELDS = (
    "target_titles",
    "title_keywords",
    "excluded_title_words",
    "avoided_companies",
    "preferred_industries",
    "skills",
)


class DistanceFields(Schema):
    zip_code: ZipCode | None = None
    radius_miles: int | None = Field(default=None, ge=MIN_RADIUS_MILES, le=MAX_RADIUS_MILES)
    include_remote: bool = True


class ProfileFields(Schema):
    target_titles: list[str] = Field(default_factory=list)
    title_keywords: list[str] = Field(default_factory=list)
    excluded_title_words: list[str] = Field(default_factory=list)
    remote_only: bool = False
    max_posting_age_days: int = Field(
        default=DEFAULT_POSTING_AGE_DAYS, ge=1, le=MAX_POSTING_AGE_DAYS
    )
    avoided_companies: list[str] = Field(default_factory=list)
    preferred_industries: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    seniority_levels: list[SeniorityLevel] = Field(default_factory=list)
    years_experience: CountInt | None = None
    summary: ProfileText | None = None
    wants: ProfileText | None = None
    avoids: ProfileText | None = None
    home_location: ProfileText | None = None
    salary_min: CountInt | None = None
    salary_target: CountInt | None = None
    salary_currency: str = Field(default=DEFAULT_CURRENCY, pattern=r"^[A-Z]{3}$")


class ProfileUpdate(ProfileFields):
    @field_validator(*TEXT_LIST_FIELDS)
    @classmethod
    def clean_and_limit(cls, values: list[str]) -> list[str]:
        entries = clean_list(values)
        if len(entries) > MAX_ENTRIES:
            raise ValueError(f"Use {MAX_ENTRIES} entries or fewer")
        if any(len(entry) > MAX_ENTRY_LENGTH for entry in entries):
            raise ValueError(f"Keep each entry to {MAX_ENTRY_LENGTH} characters or fewer")
        return entries

    @model_validator(mode="after")
    def require_target(self) -> Self:
        if not self.target_titles and not self.title_keywords:
            raise ValueError("target_titles or title_keywords must contain an entry")
        return self


class ProfileSave(ProfileUpdate):
    # The preset the answers started from, whose company list the search keeps.
    preset_id: int | None = Field(default=None, le=MAX_INTEGER)


class Profile(ProfileFields, DistanceFields):
    preset_id: int | None = None
    version: int = 0
    has_resume: bool = False
    confirmed_at: datetime | None = None
    updated_at: datetime | None = None


def clean_list(values: list[str]) -> list[str]:
    """Trims entries, drops blank ones and drops repeats that differ only in case."""
    cleaned: dict[str, str] = {}
    for value in values:
        entry = value.strip()
        if entry:
            cleaned.setdefault(entry.casefold(), entry)
    return list(cleaned.values())
