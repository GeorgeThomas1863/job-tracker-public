from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.enums import AiPurpose, JobStatus, MatchState
from app.matching.scoring import MAX_SCORE
from app.models.base import Base, EnumText, enum_check, utc_now


class UserJob(Base):
    __tablename__ = "user_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    match_state: Mapped[MatchState] = mapped_column(
        EnumText(MatchState), default=MatchState.queued, server_default="queued"
    )
    profile_version: Mapped[int] = mapped_column(Integer)
    quick_score: Mapped[int | None] = mapped_column(Integer)
    quick_reason: Mapped[str | None] = mapped_column(Text)
    score: Mapped[int | None] = mapped_column(Integer)
    category_points: Mapped[dict[str, int | None] | None] = mapped_column(JSONB)
    green_flags: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, server_default="{}")
    red_flags: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, server_default="{}")
    summary: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    status: Mapped[JobStatus | None] = mapped_column(EnumText(JobStatus))
    applied_on: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str] = mapped_column(Text, default="", server_default="")
    hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    graded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When scoring last finished with this job, whatever it decided.
    matched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint("user_id", "job_id"),
        enum_check("match_state", MatchState),
        enum_check("status", JobStatus),
        CheckConstraint(f"score BETWEEN 0 AND {MAX_SCORE}", name="score_range"),
        CheckConstraint(f"quick_score BETWEEN 0 AND {MAX_SCORE}", name="quick_score_range"),
        Index(
            "ix_user_jobs_visible_score",
            "user_id",
            "hidden_at",
            score.desc().nulls_last(),
            "job_id",
        ),
        Index("ix_user_jobs_user_status", "user_id", "status", "job_id"),
        Index("ix_user_jobs_user_state", "user_id", "match_state", "job_id"),
    )


NOT_HIDDEN = UserJob.hidden_at.is_(None)


class MatchRun(Base):
    """A user's latest scoring run."""

    __tablename__ = "match_runs"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AiUsage(Base):
    __tablename__ = "ai_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    job_id: Mapped[int | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="SET NULL"), index=True
    )
    purpose: Mapped[AiPurpose] = mapped_column(EnumText(AiPurpose))
    model: Mapped[str] = mapped_column(Text)
    input_tokens: Mapped[int] = mapped_column(Integer)
    output_tokens: Mapped[int] = mapped_column(Integer)
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(14, 8))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )

    __table_args__ = (
        enum_check("purpose", AiPurpose),
        CheckConstraint(
            "input_tokens >= 0 AND output_tokens >= 0 AND cost_usd >= 0", name="usage_nonnegative"
        ),
        Index("ix_ai_usage_user_day", "user_id", "created_at"),
    )
