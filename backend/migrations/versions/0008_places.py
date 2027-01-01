"""Adds the map position of every US zip code and town.

Revision ID: 0008_places
Revises: 0007_preset_companies
"""

import sqlalchemy as sa
from alembic import op

revision = "0008_places"
down_revision = "0007_preset_companies"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "zip_codes",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("latitude", sa.Double(), nullable=False),
        sa.Column("longitude", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_zip_codes")),
    )
    op.create_table(
        "towns",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("search_name", sa.Text(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("latitude", sa.Double(), nullable=False),
        sa.Column("longitude", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_towns")),
    )
    op.create_index("ix_towns_state_search_name", "towns", ["state", "search_name"])


def downgrade() -> None:
    op.drop_table("towns")
    op.drop_table("zip_codes")
