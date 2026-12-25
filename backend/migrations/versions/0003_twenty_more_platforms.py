from alembic import op

revision = "0003_twenty_more_platforms"
down_revision = "0002_more_platforms"
branch_labels = None
depends_on = None

EARLIER = (
    "workday",
    "greenhouse",
    "ashby",
    "oracle",
    "successfactors",
    "lever",
    "icims",
    "comeet",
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
ADDED = (
    "sitemap",
    "dayforce",
    "adpcx",
    "adp",
    "paylocity",
    "gem",
    "applicantpro",
    "brassring",
    "jibe",
    "paycom",
    "taleobe",
    "recruitee",
    "breezy",
    "pinpoint",
    "hrmdirect",
    "metacareers",
    "google",
    "apple",
    "amazon",
    "walmart",
)
NAME = "ck_companies_platform_values"


def upgrade() -> None:
    op.drop_constraint(NAME, "companies", type_="check")
    op.create_check_constraint(NAME, "companies", f"platform IN {EARLIER + ADDED}")


def downgrade() -> None:
    op.drop_constraint(NAME, "companies", type_="check")
    op.execute(f"DELETE FROM companies WHERE platform IN {ADDED}")
    op.create_check_constraint(NAME, "companies", f"platform IN {EARLIER}")
