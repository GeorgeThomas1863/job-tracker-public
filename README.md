# Job Finder

A job list for a small group. Each user signs up, picks a preset or describes the work he or she wants, and sees a private, scored list. Everyone shares one pool of jobs scraped from company boards. It holds US jobs, remote jobs, and jobs whose country is not clear.

Run every command below from the project folder.

## Install first

- [uv](https://docs.astral.sh/uv/) (it installs Python 3.13)
- Node 22.12 or newer
- PostgreSQL 18
- An Anthropic API key

## Settings

The app reads a file named `.env` in the project folder, one `NAME=value` per line.

Required:

- `DATABASE_URL`: the database, written as `postgresql://<user>:<password>@<host>:<port>/<database>`
- `ANTHROPIC_API_KEY`: your Anthropic key
- `PW`: the site password. Everyone types it before the login page, and again after 24 hours or a backend restart
- `FRONTEND_PORT`: port for the web page
- `BACKEND_PORT`: port for the API

Optional:

- `APP_URL`: the address users open, default `http://localhost:<FRONTEND_PORT>`. If you set it, its port must match. Saving or signing up fails from any other address
- `SCRAPE_CRON`: when the daily scrape runs, in UTC, default 05:00
- `USER_DAILY_AI_LIMIT_USD`: AI spend allowed per user per day, default 1.00
- `SMTP_HOST`: mail server. Without it, emails print in the backend terminal
- `SMTP_PORT`: mail server port, default 587
- `SMTP_USER`: mail account name
- `SMTP_PASSWORD`: mail account password
- `EMAIL_FROM`: sender address

Testing:

- `APP_ENV_FILE`: a shell variable with the full path of a different settings file
- `AI_MODE`: `fake` gives fixed AI answers at no cost

## First-time setup

1. Create an empty database, in pgAdmin or with `createdb -U postgres job_finder`.
2. Write the `.env` file with the five required settings.
3. Install:

       uv sync --project backend
       npm --prefix frontend ci

4. Create the tables:

       uv run --project backend python -m app.cli init-db

5. Start the backend and frontend (next section), open `http://localhost:<FRONTEND_PORT>`, enter the site password and sign up. Open the verification link that prints in the backend terminal (or arrives by email when SMTP is set).
6. Make yourself the admin:

       uv run --project backend python -m app.cli make-admin <your-email>

7. Load the companies from a Job Finder company file:

       uv run --project backend python -m app.cli import-companies <path-to-slugs.json>

## Daily use

Run each in its own terminal, then open `http://localhost:<FRONTEND_PORT>`. Restart both after changing a port.

    uv run --project backend backend/main.py
    npm --prefix frontend run dev

The backend command starts the API and the worker, which does the scraping and scoring. If either one crashes, both stop.

## Presets

A preset is a ready-made profile. A new user can pick one and skip the profile form. Presets are shared: anyone can edit one on the Profile page, and the edit applies to everyone who uses it.

To add a preset, add an entry to `backend/app/presets/starter_presets.json`, then run `init-db` again. The entry needs a `name` and at least one of `target_titles` or `title_keywords`. `init-db` only adds presets the database lacks, so it never undoes edits made in the app.

## Check the AI and a company board

One real AI grade of a sample job, with its cost:

    uv run --project backend python -m app.cli check-ai

List one company's jobs without saving them:

    uv run --project backend python -m app.cli check-board <platform> <board-id>

Platforms: `workday`, `greenhouse`, `ashby`, `oracle`, `successfactors`, `lever`, `icims`, `comeet`, `smartrecruiters`, `workable`, `bamboohr`, `rippling`, `jazzhr`, `jobvite`, `ukg`, `phenom`, `eightfold`, `legacyicims`, `avature`, `taleo`, `sitemap`, `dayforce`, `adpcx`, `adp`, `paylocity`, `gem`, `applicantpro`, `brassring`, `jibe`, `paycom`, `taleobe`, `recruitee`, `breezy`, `pinpoint`, `hrmdirect`, `metacareers`, `google`, `apple`, `amazon`, `walmart`. Add `--host <host>` when the company has one.

## Demo data

Use a separate database and a separate settings file that also has `AI_MODE=fake`. Set `APP_ENV_FILE` to that file, then:

    uv run --project backend python -m app.cli init-db
    uv run --project backend python backend/scripts/seed_demo.py

It adds `admin`, `nurse`, `accountant` and `unverified` (each `<name>@example.com`, password `demo-password-123`). Never use it on a database real users can reach.

## Test

Start the throwaway database (port 5433):

    uv run --project backend python backend/scripts/test_postgres.py start

Back end:

    uv run --project backend pytest backend/tests -q --tb=line
    uv run --project backend ruff check backend
    uv run --project backend ruff format --check backend

Front end:

    npm --prefix frontend run check
    npm --prefix frontend run build

Browser tests. Install the browser once, from the `frontend` folder, with `npx playwright install chromium`. Then:

    npm --prefix frontend run e2e

They start their own API (port 8010) and front end (port 5183) on a new database that is dropped afterwards. Your own dev server can stay running. They never read `.env`. The API output, with the emailed links, is in `.claude/.tmp/e2e-api-8010.log`.

Stop the throwaway database:

    uv run --project backend python backend/scripts/test_postgres.py stop
