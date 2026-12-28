import {
  DEFAULT_MAX_POSTING_AGE_DAYS,
  DEFAULT_SALARY_CURRENCY,
  PAGE_SIZE,
  type BoardResult,
  type Company,
  type JobDetail,
  type JobSummary,
  type Page,
  type Profile,
  type Run,
  type User,
} from '../api/types';
import type { FakeReply } from './fakeApi';

export const LOGGED_OUT: FakeReply = {
  path: '/api/auth/me',
  status: 401,
  body: { detail: 'Not logged in' },
};

export const EMPTY_PROFILE: Profile = {
  target_titles: [],
  title_keywords: [],
  excluded_title_words: [],
  remote_only: false,
  max_posting_age_days: DEFAULT_MAX_POSTING_AGE_DAYS,
  avoided_companies: [],
  preferred_industries: [],
  skills: [],
  seniority_levels: [],
  years_experience: null,
  summary: null,
  wants: null,
  avoids: null,
  home_location: null,
  salary_min: null,
  salary_target: null,
  salary_currency: DEFAULT_SALARY_CURRENCY,
  preset_id: null,
  version: 0,
  has_resume: false,
  confirmed_at: null,
  updated_at: null,
};

export const CONFIRMED_PROFILE: Profile = {
  ...EMPTY_PROFILE,
  confirmed_at: '2026-12-20T10:00:00Z',
};

export function makeUser(changes: Partial<User> = {}): User {
  return {
    id: 'user-1',
    email: 'user@example.test',
    username: 'reader',
    is_verified: true,
    is_admin: false,
    has_confirmed_profile: true,
    ...changes,
  };
}

export function makeJob(changes: Partial<JobDetail> = {}): JobDetail {
  return {
    id: 7,
    title: 'Ward Nurse',
    company_name: 'Acme Health',
    location: 'Boston',
    is_remote: null,
    salary: null,
    posted_at: null,
    first_seen_at: '2026-01-01T00:00:00Z',
    score: 82,
    status: null,
    is_closed: false,
    is_hidden: false,
    url: 'https://example.com/job/7',
    department: null,
    description: 'First line\nSecond line',
    summary: 'A ward role.',
    category_points: { role_fit: 40, salary: null, company: 5, location: 8, seniority: 7 },
    green_flags: ['Close to home'],
    red_flags: [],
    quick_score: 70,
    quick_reason: null,
    graded_at: null,
    applied_on: null,
    notes: '',
    ...changes,
  };
}

export function makeSummary(changes: Partial<JobSummary> = {}): JobSummary {
  return {
    total_scored: 1,
    active_applications: 0,
    waiting: 0,
    is_matching: false,
    limit_reached: false,
    daily_spend_usd: 0,
    daily_limit_usd: 1,
    ...changes,
  };
}

export function makeCompany(changes: Partial<Company> = {}): Company {
  return {
    id: 3,
    name: 'AMD',
    platform: 'icims',
    board_id: 'amd',
    host: 'careers.amd.com',
    careers_url: null,
    is_active: true,
    last_run: null,
    ...changes,
  };
}

export function makeBoardResult(changes: Partial<BoardResult> = {}): BoardResult {
  return {
    company_id: 3,
    company_name: 'AMD',
    status: 'succeeded',
    jobs_found: 0,
    jobs_new: 0,
    jobs_closed: 0,
    duration_ms: 10,
    error: null,
    finished_at: '2026-01-01T00:00:00Z',
    ...changes,
  };
}

export function makeRun(changes: Partial<Run> = {}): Run {
  return {
    id: 5,
    trigger: 'manual',
    status: 'running',
    started_at: null,
    finished_at: null,
    boards_total: 3,
    boards_done: 1,
    boards_failed: 0,
    jobs_found: 9,
    jobs_new: 2,
    jobs_closed: 0,
    error: null,
    ...changes,
  };
}

export function makePage<T>(items: T[]): Page<T> {
  return { items, total: items.length, page: 1, page_size: PAGE_SIZE };
}
