from sqlalchemy import Boolean, Index, Integer, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.enums import Platform
from app.models.base import Base, EnumText, enum_check
from app.models.presets import Preset


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    platform: Mapped[Platform] = mapped_column(EnumText(Platform))
    board_id: Mapped[str] = mapped_column(Text)
    host: Mapped[str | None] = mapped_column(Text)
    home_zip: Mapped[str | None] = mapped_column(Text)
    careers_url: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", index=True
    )
    presets: Mapped[list[Preset]] = relationship(
        secondary="preset_companies", order_by=Preset.name, lazy="selectin"
    )

    __table_args__ = (
        enum_check("platform", Platform),
        UniqueConstraint("platform", "board_id", "host", postgresql_nulls_not_distinct=True),
        Index("ix_companies_name_lower", func.lower(name)),
        Index(
            "ix_companies_name_search",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
    )
