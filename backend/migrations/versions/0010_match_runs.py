"""Records each user's latest scoring run, so its progress can be shown."""

import sqlalchemy as sa
from alembic import op

revision = "0010_match_runs"
down_revision = "0009_distance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_jobs", sa.Column("matched_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "match_runs",
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("match_runs")
    op.drop_column("user_jobs", "matched_at")
