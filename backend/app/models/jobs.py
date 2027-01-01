from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
    or_,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.enums import DescriptionState
from app.models.base import Base, EnumText, enum_check, utc_now

# The United States and its territories, which job sites also list under their own codes.
US_COUNTRY_CODES = ("US", "PR", "GU", "VI", "AS", "MP")


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    source_id: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    is_title_guessed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    department: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(Text)
    # The location text that the job's places were worked out from.
    placed_location: Mapped[str | None] = mapped_column(Text)
    country_codes: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, server_default="{}")
    is_remote: Mapped[bool | None] = mapped_column(Boolean)
    salary: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    description_state: Mapped[DescriptionState] = mapped_column(
        EnumText(DescriptionState), default=DescriptionState.pending, server_default="pending"
    )
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    missed_listings: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("company_id", "source_id"),
        enum_check("description_state", DescriptionState),
        CheckConstraint("missed_listings >= 0", name="missed_listings_nonnegative"),
        Index(
            "ix_jobs_title_search",
            "title",
            postgresql_using="gin",
            postgresql_ops={"title": "gin_trgm_ops"},
        ),
        Index(
            "ix_jobs_department_search",
            "department",
            postgresql_using="gin",
            postgresql_ops={"department": "gin_trgm_ops"},
        ),
        Index("ix_jobs_countries", "country_codes", postgresql_using="gin"),
        Index("ix_jobs_posted", "posted_at", "id"),
        Index("ix_jobs_title", "title", "id"),
    )


IS_OPEN = Job.closed_at.is_(None)
IS_US_OR_REMOTE = or_(
    Job.country_codes.overlap(US_COUNTRY_CODES),
    func.cardinality(Job.country_codes) == 0,
    Job.is_remote.is_(True),
)
# A job with no posting date counts from the day it was first seen.
POSTING_DATE = func.coalesce(Job.posted_at, Job.first_seen_at)
Index("ix_jobs_open_recent", POSTING_DATE.desc(), postgresql_where=IS_OPEN)
