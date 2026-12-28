"""Removes the country choice from profiles. Every search covers the US and remote jobs.

Revision ID: 0005_us_only
Revises: 0004_guessed_titles
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005_us_only"
down_revision = "0004_guessed_titles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("profiles", "countries")


def downgrade() -> None:
    op.add_column(
        "profiles",
        sa.Column("countries", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
    )
