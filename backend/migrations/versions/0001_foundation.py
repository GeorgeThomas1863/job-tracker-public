import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    create_companies()
    create_login_failures()
    create_scrape_runs()
    create_users()
    create_email_tokens()
    create_jobs()
    create_profiles()
    create_scrape_run_boards()
    create_sessions()
    create_ai_usage()
    create_user_jobs()


def downgrade() -> None:
    op.drop_table("user_jobs")
    op.drop_table("ai_usage")
    op.drop_table("sessions")
    op.drop_table("scrape_run_boards")
    op.drop_table("profiles")
    op.drop_table("jobs")
    op.drop_table("email_tokens")
    op.drop_table("users")
    op.drop_table("scrape_runs")
    op.drop_table("login_failures")
    op.drop_table("companies")


def create_companies() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("platform", sa.Text(), nullable=False),
        sa.Column("board_id", sa.Text(), nullable=False),
        sa.Column("host", sa.Text(), nullable=True),
        sa.Column("careers_url", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_companies"),
        sa.CheckConstraint(
            "platform IN ('workday', 'greenhouse', 'ashby', 'oracle', 'successfactors', 'lever', 'icims', 'comeet')",
            name="ck_companies_platform_values",
        ),
        sa.UniqueConstraint(
            "platform",
            "board_id",
            "host",
            name="uq_companies_platform",
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index("ix_companies_is_active", "companies", ["is_active"])
    op.create_index("ix_companies_name_lower", "companies", [sa.text("lower(name)")])
    op.create_index(
        "ix_companies_name_search",
        "companies",
        ["name"],
        postgresql_using="gin",
        postgresql_ops={"name": "gin_trgm_ops"},
    )


def create_login_failures() -> None:
    op.create_table(
        "login_failures",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("identifier", sa.Text(), nullable=False),
        sa.Column("ip_address", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_login_failures"),
    )
    op.create_index(
        "ix_login_failures_account_address_time",
        "login_failures",
        ["identifier", "ip_address", "created_at"],
    )


def create_scrape_runs() -> None:
    op.create_table(
        "scrape_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("trigger", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="queued", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("boards_total", sa.Integer(), server_default="0", nullable=False),
        sa.Column("boards_done", sa.Integer(), server_default="0", nullable=False),
        sa.Column("boards_failed", sa.Integer(), server_default="0", nullable=False),
        sa.Column("jobs_found", sa.Integer(), server_default="0", nullable=False),
        sa.Column("jobs_new", sa.Integer(), server_default="0", nullable=False),
        sa.Column("jobs_closed", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_scrape_runs"),
        sa.CheckConstraint(
            "trigger IN ('schedule', 'manual')", name="ck_scrape_runs_trigger_values"
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'stopping', 'stopped', 'finished', 'failed')",
            name="ck_scrape_runs_status_values",
        ),
    )
    op.create_index(
        "uq_scrape_runs_one_active",
        "scrape_runs",
        [sa.text("(1)")],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'running', 'stopping')"),
    )


def create_users() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("username", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_admin", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
    )
    op.create_index("uq_users_email_lower", "users", [sa.text("lower(email)")], unique=True)
    op.create_index("uq_users_username_lower", "users", [sa.text("lower(username)")], unique=True)


def create_email_tokens() -> None:
    op.create_table(
        "email_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_email_tokens"),
        sa.CheckConstraint("purpose IN ('verify', 'reset')", name="ck_email_tokens_purpose_values"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_email_tokens_user_id_users", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("token_hash", name="uq_email_tokens_token_hash"),
    )
    op.create_index("ix_email_tokens_expires_at", "email_tokens", ["expires_at"])
    op.create_index("ix_email_tokens_user_id", "email_tokens", ["user_id"])


def create_jobs() -> None:
    op.create_table(
        "jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("company_id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("department", sa.Text(), nullable=True),
        sa.Column("location", sa.Text(), nullable=True),
        sa.Column(
            "country_codes", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column("is_remote", sa.Boolean(), nullable=True),
        sa.Column("salary", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("description_state", sa.Text(), server_default="pending", nullable=False),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "first_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("missed_listings", sa.Integer(), server_default="0", nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_jobs"),
        sa.UniqueConstraint("company_id", "source_id", name="uq_jobs_company_id"),
        sa.CheckConstraint(
            "description_state IN ('pending', 'fetched')",
            name="ck_jobs_description_state_values",
        ),
        sa.CheckConstraint("missed_listings >= 0", name="ck_jobs_missed_listings_nonnegative"),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name="fk_jobs_company_id_companies",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_jobs_countries", "jobs", ["country_codes"], postgresql_using="gin")
    op.create_index(
        "ix_jobs_department_search",
        "jobs",
        ["department"],
        postgresql_using="gin",
        postgresql_ops={"department": "gin_trgm_ops"},
    )
    op.create_index(
        "ix_jobs_open_recent",
        "jobs",
        [sa.text("coalesce(posted_at, first_seen_at) DESC")],
        postgresql_where=sa.text("closed_at IS NULL"),
    )
    op.create_index("ix_jobs_posted", "jobs", ["posted_at", "id"])
    op.create_index("ix_jobs_title", "jobs", ["title", "id"])
    op.create_index(
        "ix_jobs_title_search",
        "jobs",
        ["title"],
        postgresql_using="gin",
        postgresql_ops={"title": "gin_trgm_ops"},
    )


def create_profiles() -> None:
    op.create_table(
        "profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "target_titles", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column(
            "title_keywords", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column(
            "excluded_title_words", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column("countries", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("remote_only", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("max_posting_age_days", sa.Integer(), server_default="90", nullable=False),
        sa.Column(
            "avoided_companies", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column(
            "preferred_industries", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column("skills", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column(
            "seniority_levels", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column("years_experience", sa.Integer(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("wants", sa.Text(), nullable=True),
        sa.Column("avoids", sa.Text(), nullable=True),
        sa.Column("home_location", sa.Text(), nullable=True),
        sa.Column("salary_min", sa.Integer(), nullable=True),
        sa.Column("salary_target", sa.Integer(), nullable=True),
        sa.Column("salary_currency", sa.Text(), server_default="USD", nullable=False),
        sa.Column("resume_text", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("user_id", name="pk_profiles"),
        sa.CheckConstraint(
            "max_posting_age_days BETWEEN 1 AND 365", name="ck_profiles_posting_age_range"
        ),
        sa.CheckConstraint("years_experience >= 0", name="ck_profiles_experience_nonnegative"),
        sa.CheckConstraint(
            "salary_min >= 0 AND salary_target >= 0", name="ck_profiles_salary_nonnegative"
        ),
        sa.CheckConstraint(
            "seniority_levels <@ ARRAY['entry','mid','senior','lead','manager','director','executive']::text[]",
            name="ck_profiles_seniority_values",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_profiles_user_id_users", ondelete="CASCADE"
        ),
    )


def create_scrape_run_boards() -> None:
    op.create_table(
        "scrape_run_boards",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("company_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("jobs_found", sa.Integer(), server_default="0", nullable=False),
        sa.Column("jobs_new", sa.Integer(), server_default="0", nullable=False),
        sa.Column("jobs_closed", sa.Integer(), server_default="0", nullable=False),
        sa.Column("duration_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_scrape_run_boards"),
        sa.UniqueConstraint("run_id", "company_id", name="uq_scrape_run_boards_run_id"),
        sa.CheckConstraint(
            "status IN ('succeeded', 'incomplete', 'failed')",
            name="ck_scrape_run_boards_status_values",
        ),
        sa.CheckConstraint("duration_ms >= 0", name="ck_scrape_run_boards_duration_nonnegative"),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["scrape_runs.id"],
            name="fk_scrape_run_boards_run_id_scrape_runs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name="fk_scrape_run_boards_company_id_companies",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_scrape_run_boards_company_recent", "scrape_run_boards", ["company_id", "finished_at"]
    )


def create_sessions() -> None:
    op.create_table(
        "sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sessions"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_sessions_user_id_users", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("token_hash", name="uq_sessions_token_hash"),
    )
    op.create_index("ix_sessions_expires_at", "sessions", ["expires_at"])
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])


def create_ai_usage() -> None:
    op.create_table(
        "ai_usage",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=True),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("cost_usd", sa.Numeric(14, 8), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ai_usage"),
        sa.CheckConstraint(
            "purpose IN ('profile_draft', 'quick_check', 'grade')",
            name="ck_ai_usage_purpose_values",
        ),
        sa.CheckConstraint(
            "input_tokens >= 0 AND output_tokens >= 0 AND cost_usd >= 0",
            name="ck_ai_usage_usage_nonnegative",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_ai_usage_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["job_id"], ["jobs.id"], name="fk_ai_usage_job_id_jobs", ondelete="SET NULL"
        ),
    )
    op.create_index("ix_ai_usage_job_id", "ai_usage", ["job_id"])
    op.create_index("ix_ai_usage_user_day", "ai_usage", ["user_id", "created_at"])


def create_user_jobs() -> None:
    op.create_table(
        "user_jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("match_state", sa.Text(), server_default="queued", nullable=False),
        sa.Column("profile_version", sa.Integer(), nullable=False),
        sa.Column("quick_score", sa.Integer(), nullable=True),
        sa.Column("quick_reason", sa.Text(), nullable=True),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("category_points", postgresql.JSONB(), nullable=True),
        sa.Column("green_flags", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("red_flags", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("model", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=True),
        sa.Column("applied_on", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("hidden_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("graded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_jobs"),
        sa.UniqueConstraint("user_id", "job_id", name="uq_user_jobs_user_id"),
        sa.CheckConstraint(
            "match_state IN ('queued', 'rejected', 'graded', 'failed')",
            name="ck_user_jobs_match_state_values",
        ),
        sa.CheckConstraint(
            "status IN ('applied', 'phone_screen', 'early_interviews', 'final_interviews', 'offer', 'rejected_after_interview', 'rejected_ignored', 'not_interested')",
            name="ck_user_jobs_status_values",
        ),
        sa.CheckConstraint("score BETWEEN 0 AND 100", name="ck_user_jobs_score_range"),
        sa.CheckConstraint("quick_score BETWEEN 0 AND 100", name="ck_user_jobs_quick_score_range"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_user_jobs_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["job_id"], ["jobs.id"], name="fk_user_jobs_job_id_jobs", ondelete="CASCADE"
        ),
    )
    op.create_index("ix_user_jobs_job_id", "user_jobs", ["job_id"])
    op.create_index("ix_user_jobs_user_state", "user_jobs", ["user_id", "match_state", "job_id"])
    op.create_index("ix_user_jobs_user_status", "user_jobs", ["user_id", "status", "job_id"])
    op.create_index(
        "ix_user_jobs_visible_score",
        "user_jobs",
        ["user_id", "hidden_at", sa.text("score DESC NULLS LAST"), "job_id"],
    )
