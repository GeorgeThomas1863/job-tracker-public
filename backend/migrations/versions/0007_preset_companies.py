"""Lets a preset list its own companies, and a scrape run cover one preset's companies.

Revision ID: 0007_preset_companies
Revises: 0006_presets
"""

import sqlalchemy as sa
from alembic import op

revision = "0007_preset_companies"
down_revision = "0006_presets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "preset_companies",
        sa.Column("preset_id", sa.Integer(), nullable=False),
        sa.Column("company_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["preset_id"],
            ["presets.id"],
            name=op.f("fk_preset_companies_preset_id_presets"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_preset_companies_company_id_companies"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("preset_id", "company_id", name=op.f("pk_preset_companies")),
    )
    op.create_index(op.f("ix_preset_companies_company_id"), "preset_companies", ["company_id"])
    op.add_column("scrape_runs", sa.Column("preset_id", sa.Integer()))
    op.create_foreign_key(
        op.f("fk_scrape_runs_preset_id_presets"),
        "scrape_runs",
        "presets",
        ["preset_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_column("scrape_runs", "preset_id")
    op.drop_table("preset_companies")
