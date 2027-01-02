# Job Finder (public, multi-user)

FastAPI + PostgreSQL backend, React + Vite frontend. `README.md` has setup, settings and every command. This file holds only what is easy to get wrong.

This file is public. Notes about one person's machine go in `CLAUDE.local.md`, which git ignores.

## Ports

| Port | Use |
|---|---|
| `FRONTEND_PORT`, `BACKEND_PORT` | The developer's own dev servers. Never stop, restart or bind |
| 5433 | Throwaway test PostgreSQL. Claude may start and stop it |
| 5183, 8010 | Browser tests, which start and stop their own servers |

Any other PostgreSQL server may hold real data. Claude may query it, but must ask before changing anything in it.

## Testing

Start the test database first. Without it every backend test errors with "connection refused" on 5433, which is not a code failure. In Git Bash, send the output of `start` to a file, because the database keeps the terminal's output open:

    uv run --no-sync --project backend python backend/scripts/test_postgres.py start < /dev/null > .claude/.tmp/start.txt 2>&1

Stop it when done, with the same script and `stop`. If it was already running before you started, leave it running.

| What | Command | Time |
|---|---|---|
| Backend | `uv run --no-sync --project backend pytest backend/tests -q --tb=short` | 3.5 min |
| Backend lint | `uv run --no-sync --project backend ruff check backend`, then `ruff format --check backend` | seconds |
| Frontend | `npm --prefix frontend run check` (no database needed) | 20 s |
| Browser | `npm --prefix frontend run e2e` | 1 min |

- Most of the backend time is `backend/tests/platforms` (2 min of it). Each pytest run makes its own database, so run that folder and the others at the same time as separate commands.
- `--no-sync` leaves the installed packages alone while a dev backend is running. If `uv.lock` changed, check first with `uv sync --project backend --locked --dry-run`.
- Browser tests can run while a dev server is up. Vite allows one server per cache folder, so `playwright.config.ts` gives the tests their own through `VITE_CACHE_DIR`. Do not use `--bypass-lock`: two servers would then share one cache.
- To try anything that writes data, use the browser tests or the demo server (`backend/scripts/serve_e2e.py`, logins in `README.md` under "Demo data").

## Settings without reading the secret file

- `backend/app/config.py` lists every setting. `frontend/vite.config.ts` reads the two ports from the same file.
- `APP_ENV_FILE` (shell variable) points both at another file, and an empty value means no file. Tests do this, so they never load the real one.
- `APP_URL` must match the address in the browser exactly. Any other origin gets a 403 on every save (`backend/app/middleware.py`).

## How it fits together

- `backend/main.py` runs two programs, `app.run_api` and `app.run_worker`. If one stops, so does the other.
- The site password (`PW`, `backend/app/site_access/`) blocks every API path except `/api/health` and `/api/site-access`, before any account check.
- The worker takes scrape and match tasks from a Procrastinate queue kept in the same PostgreSQL (`backend/app/queue.py`, `tasks.py`).
- One scraper per platform: `backend/app/scrapers/platforms/<platform>.py`, found by its name in the `Platform` enum. It must expose `fetcher`. Shared helpers sit in the same folder (`requesting.py`, `listings.py`, `fields.py`, `embedded_job.py`, `html_boards.py`).
- A scraper may report `is_complete` only when every page loaded and the count reaches any total the site gives. A false "complete" closes real jobs.
- The distance rule lives in `backend/app/places/area.py`. `jobs.placed_location` records the text used to place a job; a difference from `location` means it needs placing again.
- A preset is only a starting point: saving writes the user's own `profiles` row, and nothing in the app edits a preset. `profiles.preset_id` records where the answers started; only that preset's company list still applies to the user. Searching all companies instead saves it as null, which also forgets where the answers started.
- A preset's distance is copied only when a user without a zip code starts from it (`backend/app/profile/service.py`).
- A preset with no rows in `preset_companies` covers every company (`backend/app/presets/companies.py`). Search and scrape runs use `covers_company`. The job list calls `find_limiting_preset` first, because one combined condition makes it scan every job.
- The dashboard copies job-finder's look: colors in `frontend/src/styles/tokens.css`, row colors in `pages/jobs/jobs.module.css`. There is no dark theme.
- The profile popup (`pages/profile/ProfileDialog.tsx`) and Run Stats (`pages/runStats/`) open from the address, `?profile=open` and `?stats=open` (`hooks/useUrlFlag.ts`). Signup and login send a user without a confirmed profile to `/jobs?profile=open`.
- The popup saves the distance before the profile, because starting from a preset with miles is refused without a zip code.
- Run Stats counts come from `backend/app/matching/progress.py`: jobs whose `user_jobs.matched_at` is not before the start of the user's row in `match_runs`. Each job is graded right after it passes the filter, so grading has no total of its own.
- After adding a database migration, `python -m app.cli init-db` must be run again. It keeps existing data.

## Project rules

- Tests never use the live network or real AI. `check-ai` costs real money, so ask before running it.
