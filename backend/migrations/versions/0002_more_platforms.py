import sqlalchemy as sa
from alembic import op

revision = "0002_more_platforms"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None

FIRST_PLATFORMS = (
    "workday",
    "greenhouse",
    "ashby",
    "oracle",
    "successfactors",
    "lever",
    "icims",
    "comeet",
)
ADDED_PLATFORMS = (
    "smartrecruiters",
    "workable",
    "bamboohr",
    "rippling",
    "jazzhr",
    "jobvite",
    "ukg",
    "phenom",
    "eightfold",
    "legacyicims",
    "avature",
    "taleo",
)
NAME = "ck_companies_platform_values"


def upgrade() -> None:
    op.drop_constraint(NAME, "companies", type_="check")
    allow_platforms(FIRST_PLATFORMS + ADDED_PLATFORMS)


def downgrade() -> None:
    op.drop_constraint(NAME, "companies", type_="check")
    added = sa.bindparam("added", ADDED_PLATFORMS, expanding=True)
    op.execute(sa.text("DELETE FROM companies WHERE platform IN :added").bindparams(added))
    allow_platforms(FIRST_PLATFORMS)


def allow_platforms(platforms: tuple[str, ...]) -> None:
    values = ", ".join(f"'{platform}'" for platform in platforms)
    op.create_check_constraint(NAME, "companies", f"platform IN ({values})")
