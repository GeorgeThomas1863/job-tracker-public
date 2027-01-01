from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.enums import ACTIVE_RUN_STATUSES, BoardStatus, RunStatus, RunTrigger
from app.models.base import Base, EnumText, enum_check, sql_values

ONE_ACTIVE_RUN_INDEX = "uq_scrape_runs_one_active"


class ScrapeRun(Base):
    __tablename__ = "scrape_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trigger: Mapped[RunTrigger] = mapped_column(EnumText(RunTrigger))
    status: Mapped[RunStatus] = mapped_column(
        EnumText(RunStatus), default=RunStatus.queued, server_default="queued"
    )
    # Set when the run covers only one preset's companies.
    preset_id: Mapped[int | None] = mapped_column(ForeignKey("presets.id", ondelete="SET NULL"))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    boards_total: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    boards_done: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    boards_failed: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    jobs_found: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    jobs_new: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    jobs_closed: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        enum_check("trigger", RunTrigger),
        enum_check("status", RunStatus),
        Index(
            ONE_ACTIVE_RUN_INDEX,
            text("(1)"),
            unique=True,
            postgresql_where=text(f"status IN ({sql_values(ACTIVE_RUN_STATUSES)})"),
        ),
    )


class ScrapeRunBoard(Base):
    __tablename__ = "scrape_run_boards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("scrape_runs.id", ondelete="CASCADE"))
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    status: Mapped[BoardStatus] = mapped_column(EnumText(BoardStatus))
    jobs_found: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    jobs_new: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    jobs_closed: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error: Mapped[str | None] = mapped_column(Text)
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("run_id", "company_id"),
        enum_check("status", BoardStatus),
        CheckConstraint("duration_ms >= 0", name="duration_nonnegative"),
        Index("ix_scrape_run_boards_company_recent", "company_id", "finished_at"),
    )
