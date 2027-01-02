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

5. Load the map position of every US zip code and town. It takes under a minute, and running it again updates them:

       uv run --project backend python -m app.cli load-places

6. Start the backend and frontend (next section), open `http://localhost:<FRONTEND_PORT>`, enter the site password and sign up.
7. Make yourself the admin:

       uv run --project backend python -m app.cli make-admin <your-email>

8. Load the companies from a Job Finder company file:

       uv run --project backend python -m app.cli import-companies <path-to-slugs.json>

## Daily use

Run each in its own terminal, then open `http://localhost:<FRONTEND_PORT>`. Restart both after changing a port.

    uv run --project backend backend/main.py
    npm --prefix frontend run dev

The backend command starts the API and the worker, which does the scraping and scoring. If either one crashes, both stop.

## Presets

A preset is a set of ready-made answers to start from. A new user can pick one in the job profile popup and save without answering anything else. Picking one fills in the form, and every answer can be changed at once. Saving stores the answers for that user only, so once anything is changed they are the user's own settings. Nobody can edit a preset in the app.

To add a preset, add an entry to `backend/app/presets/starter_presets.json`, then run `init-db` again. The entry needs a `name` and at least one of `target_titles` or `title_keywords`. `init-db` only adds presets the database lacks and never changes existing ones, so a later edit of the starter file does not reach a preset already in the database.

A preset can have its own list of companies. A user who started from it is matched only to jobs at those companies and sees only those jobs, plus any job he or she has given a status, even after changing the answers. The list is the one part of a preset that stays linked to the user: a change an admin makes to it applies to him or her too. To search every company, untick "Search only the {name} preset's {n} companies" in the popup and save. The answers then no longer count as started from that preset, so its starting distance is not filled in either. To get its company list back, pick the preset again, which replaces the answers. A preset with an empty list covers every company, as do answers that did not start from a preset. A company can be on several presets.

An admin manages the lists on the Companies page: pick a preset on the left, then add or remove companies one at a time or all that match the search. To replace a preset's whole list, put one company name per line in a file and run:

    uv run --project backend python -m app.cli set-preset-companies <preset> <path-to-names.txt>

The daily scrape covers every company. On the Runs page an admin can start a run for one preset's companies only.

## Distance

Above the job list or in the job profile popup, enter a known five-digit US zip code and a whole number of miles from 1 to 500, then save. Miles start at 30 and remote jobs are included by default. Clear the zip code to remove the filter. Distance is a straight line; jobs with a saved status stay visible. Remote jobs only makes the distance filter inactive. With remote jobs turned off, a remote job still passes if it names a nearby town.

Distance belongs to each user. A preset supplies starting values only when a user without a zip code switches to it and saves; a preset with miles but no zip code then requires a zip code from the user. Saving again on the same preset changes nothing about the distance.

Admins can set a company's home zip code on Companies. Jobs with unknown places use it when available; otherwise those jobs are skipped. A vague listing can have its page read first to find a place.

## Zip codes and towns

`load-places` downloads them from the US Census Bureau and [GeoNames](https://www.geonames.org) (licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The distance filter uses these positions to match jobs.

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

It adds `admin`, `nurse` and `accountant` (each `<name>@example.com`, password `demo-password-123`). Never use it on a database real users can reach.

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
