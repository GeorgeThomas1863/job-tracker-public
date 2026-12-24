from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Text, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.enums import SeniorityLevel
from app.models.auth import NOT_DISABLED, User
from app.models.base import Base, sql_values, utc_now

DEFAULT_POSTING_AGE_DAYS = 90
MAX_POSTING_AGE_DAYS = 365
DEFAULT_CURRENCY = "USD"


class Profile(Base):
    __tablename__ = "profiles"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    target_titles: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, server_default="{}")
    title_keywords: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default="{}"
    )
    excluded_title_words: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default="{}"
    )
    countries: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, server_default="{}")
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
    resume_text: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, server_default=func.now()
    )

    __table_args__ = (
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


CONFIRMED_PROFILE = Profile.confirmed_at.is_not(None)
# Matching runs only for these users.
MATCHABLE_USER = (User.verified_at.is_not(None), NOT_DISABLED, CONFIRMED_PROFILE)
