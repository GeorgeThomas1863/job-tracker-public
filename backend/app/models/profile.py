from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.auth import NOT_DISABLED
from app.models.base import Base, utc_now
from app.models.search_fields import (
    DistanceFields,
    SearchFields,
    distance_field_check,
    search_field_checks,
)


class Profile(DistanceFields, SearchFields, Base):
    __tablename__ = "profiles"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    # The preset the answers started from. Only its company list still applies to this user.
    preset_id: Mapped[int | None] = mapped_column(
        ForeignKey("presets.id", ondelete="SET NULL"), index=True
    )
    resume_text: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, server_default=func.now()
    )

    __table_args__ = (
        *search_field_checks(),
        distance_field_check(),
        CheckConstraint(
            "(zip_code IS NULL) = (radius_miles IS NULL)", name="distance_fields_paired"
        ),
    )


CONFIRMED_PROFILE = Profile.confirmed_at.is_not(None)
# Matching runs only for these users.
MATCHABLE_USER = (NOT_DISABLED, CONFIRMED_PROFILE)
