"""Marks job titles read from a link rather than from the job's own page.

Revision ID: 0004_guessed_titles
Revises: 0003_twenty_more_platforms
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_guessed_titles"
down_revision = "0003_twenty_more_platforms"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "jobs",
        sa.Column("is_title_guessed", sa.Boolean, server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("jobs", "is_title_guessed")
