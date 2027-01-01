from sqlalchemy import CheckConstraint, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.search_fields import (
    DistanceFields,
    SearchFields,
    distance_field_check,
    search_field_checks,
)


class Preset(DistanceFields, SearchFields, Base):
    __tablename__ = "presets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, unique=True)

    __table_args__ = (
        *search_field_checks(),
        distance_field_check(),
        CheckConstraint(
            "zip_code IS NULL OR radius_miles IS NOT NULL", name="distance_fields_paired"
        ),
    )


class PresetCompany(Base):
    """Puts a company on a preset's list. A preset with an empty list covers every company."""

    __tablename__ = "preset_companies"

    preset_id: Mapped[int] = mapped_column(
        ForeignKey("presets.id", ondelete="CASCADE"), primary_key=True
    )
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True, index=True
    )
