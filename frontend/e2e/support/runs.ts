import type { Page } from '@playwright/test';
import type { BoardResult, Run, RunDetail, RunPage } from '../../src/api/types';

const FINISHED_AT = '2026-01-01T00:05:00Z';

const RUN: Run = {
  id: 1,
  preset_id: null,
  trigger: 'schedule',
  status: 'finished',
  started_at: '2026-01-01T00:00:00Z',
  finished_at: FINISHED_AT,
  boards_total: 2,
  boards_done: 2,
  boards_failed: 1,
  jobs_found: 1234,
  jobs_new: 56,
  jobs_closed: 7,
  error: null,
};

const FAILED_BOARD: BoardResult = {
  company_id: 1,
  company_name: 'Brightwater Group Regional Health Partnership',
  status: 'failed',
  jobs_found: 0,
  jobs_new: 0,
  jobs_closed: 0,
  duration_ms: 30_000,
  error: 'GET https://careers.example.com/very/long/path/that/never/breaks?page=1 returned 503',
  finished_at: FINISHED_AT,
};

// The demo database has no finished runs, and a real one would need the live job boards.
export async function mockRuns(page: Page) {
  const runs: RunPage = { items: [RUN], total: 1, page: 1, page_size: 50 };
  const detail: RunDetail = { run: RUN, boards: [FAILED_BOARD] };
  await page.route(/\/api\/admin\/runs(\?.*)?$/, (route) => route.fulfill({ json: runs }));
  await page.route(/\/api\/admin\/runs\/1$/, (route) => route.fulfill({ json: detail }));
}
