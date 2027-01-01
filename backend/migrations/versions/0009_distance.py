"""Adds distance settings and job positions."""

import sqlalchemy as sa
from alembic import op

revision = "0009_distance"
down_revision = "0008_places"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("profiles", "presets"):
        op.add_column(table, sa.Column("zip_code", sa.Text(), nullable=True))
        op.add_column(table, sa.Column("radius_miles", sa.Integer(), nullable=True))
        op.add_column(
            table, sa.Column("include_remote", sa.Boolean(), nullable=False, server_default="true")
        )
        op.create_check_constraint("radius_miles_range", table, "radius_miles BETWEEN 1 AND 500")
    op.create_check_constraint(
        "distance_fields_paired", "profiles", "(zip_code IS NULL) = (radius_miles IS NULL)"
    )
    op.create_check_constraint(
        "distance_fields_paired", "presets", "zip_code IS NULL OR radius_miles IS NOT NULL"
    )
    op.add_column("jobs", sa.Column("placed_location", sa.Text(), nullable=True))
    op.add_column("companies", sa.Column("home_zip", sa.Text(), nullable=True))
    op.create_table(
        "job_places",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "job_id", sa.Integer(), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("latitude", sa.Double(), nullable=False),
        sa.Column("longitude", sa.Double(), nullable=False),
    )
    op.create_index("ix_job_places_job_id", "job_places", ["job_id"])


def downgrade() -> None:
    op.drop_table("job_places")
    op.drop_column("companies", "home_zip")
    op.drop_column("jobs", "placed_location")
    for table in ("profiles", "presets"):
        op.drop_constraint(op.f(f"ck_{table}_distance_fields_paired"), table, type_="check")
        op.drop_constraint(op.f(f"ck_{table}_radius_miles_range"), table, type_="check")
        for column in ("include_remote", "radius_miles", "zip_code"):
            op.drop_column(table, column)
