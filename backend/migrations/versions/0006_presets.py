"""Adds shared presets and records which one each profile follows.

Revision ID: 0006_presets
Revises: 0005_us_only
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006_presets"
down_revision = "0005_us_only"
branch_labels = None
depends_on = None

TEXT_LISTS = (
    "target_titles",
    "title_keywords",
    "excluded_title_words",
    "avoided_companies",
    "preferred_industries",
    "skills",
    "seniority_levels",
)
SENIORITY_LEVELS = "'entry', 'mid', 'senior', 'lead', 'manager', 'director', 'executive'"


def upgrade() -> None:
    op.create_table(
        "presets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        *[
            sa.Column(name, postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False)
            for name in TEXT_LISTS
        ],
        sa.Column("remote_only", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("max_posting_age_days", sa.Integer(), server_default="90", nullable=False),
        sa.Column("years_experience", sa.Integer()),
        sa.Column("summary", sa.Text()),
        sa.Column("wants", sa.Text()),
        sa.Column("avoids", sa.Text()),
        sa.Column("home_location", sa.Text()),
        sa.Column("salary_min", sa.Integer()),
        sa.Column("salary_target", sa.Integer()),
        sa.Column("salary_currency", sa.Text(), server_default="USD", nullable=False),
        sa.CheckConstraint(
            "max_posting_age_days BETWEEN 1 AND 365", name=op.f("ck_presets_posting_age_range")
        ),
        sa.CheckConstraint("years_experience >= 0", name=op.f("ck_presets_experience_nonnegative")),
        sa.CheckConstraint(
            "salary_min >= 0 AND salary_target >= 0", name=op.f("ck_presets_salary_nonnegative")
        ),
        sa.CheckConstraint(
            f"seniority_levels <@ ARRAY[{SENIORITY_LEVELS}]::text[]",
            name=op.f("ck_presets_seniority_values"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_presets")),
        sa.UniqueConstraint("name", name=op.f("uq_presets_name")),
    )
    op.add_column("profiles", sa.Column("preset_id", sa.Integer()))
    op.create_foreign_key(
        op.f("fk_profiles_preset_id_presets"),
        "profiles",
        "presets",
        ["preset_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(op.f("ix_profiles_preset_id"), "profiles", ["preset_id"])


def downgrade() -> None:
    op.drop_column("profiles", "preset_id")
    op.drop_table("presets")
