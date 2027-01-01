from sqlalchemy import Boolean, CheckConstraint, Integer, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.enums import SeniorityLevel
from app.models.base import sql_values

DEFAULT_POSTING_AGE_DAYS = 90
MAX_POSTING_AGE_DAYS = 365
DEFAULT_CURRENCY = "USD"


class SearchFields:
    """The columns that describe wanted jobs, shared by profiles and presets."""

    target_titles: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, server_default="{}")
    title_keywords: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default="{}"
    )
    excluded_title_words: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default="{}"
    )
    remote_only: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    max_posting_age_days: Mapped[int] = mapped_column(
        Integer, default=DEFAULT_POSTING_AGE_DAYS, server_default=str(DEFAULT_POSTING_AGE_DAYS)
    )
    avoided_companies: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default="{}"
    )
    preferred_industries: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default="{}"
    )
    skills: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, server_default="{}")
    seniority_levels: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default="{}"
    )
    years_experience: Mapped[int | None] = mapped_column(Integer)
    summary: Mapped[str | None] = mapped_column(Text)
    wants: Mapped[str | None] = mapped_column(Text)
    avoids: Mapped[str | None] = mapped_column(Text)
    home_location: Mapped[str | None] = mapped_column(Text)
    salary_min: Mapped[int | None] = mapped_column(Integer)
    salary_target: Mapped[int | None] = mapped_column(Integer)
    salary_currency: Mapped[str] = mapped_column(
        Text, default=DEFAULT_CURRENCY, server_default=DEFAULT_CURRENCY
    )


def search_field_checks() -> tuple[CheckConstraint, ...]:
    return (
        CheckConstraint(
            f"max_posting_age_days BETWEEN 1 AND {MAX_POSTING_AGE_DAYS}", name="posting_age_range"
        ),
        CheckConstraint("years_experience >= 0", name="experience_nonnegative"),
        CheckConstraint("salary_min >= 0 AND salary_target >= 0", name="salary_nonnegative"),
        CheckConstraint(
            f"seniority_levels <@ ARRAY[{sql_values(SeniorityLevel)}]::text[]",
            name="seniority_values",
        ),
    )


MIN_RADIUS_MILES = 1
MAX_RADIUS_MILES = 500


class DistanceFields:
    zip_code: Mapped[str | None] = mapped_column(Text)
    radius_miles: Mapped[int | None] = mapped_column(Integer)
    include_remote: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


def distance_field_check() -> CheckConstraint:
    return CheckConstraint(
        f"radius_miles BETWEEN {MIN_RADIUS_MILES} AND {MAX_RADIUS_MILES}",
        name="radius_miles_range",
    )
