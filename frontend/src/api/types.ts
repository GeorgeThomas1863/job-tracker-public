export const PLATFORMS = [
  'workday',
  'greenhouse',
  'ashby',
  'oracle',
  'successfactors',
  'lever',
  'icims',
  'comeet',
  'smartrecruiters',
  'workable',
  'bamboohr',
  'rippling',
  'jazzhr',
  'jobvite',
  'ukg',
  'phenom',
  'eightfold',
  'legacyicims',
  'avature',
  'taleo',
  'sitemap',
  'dayforce',
  'adpcx',
  'adp',
  'paylocity',
  'gem',
  'applicantpro',
  'brassring',
  'jibe',
  'paycom',
  'taleobe',
  'recruitee',
  'breezy',
  'pinpoint',
  'hrmdirect',
  'metacareers',
  'google',
  'apple',
  'amazon',
  'walmart',
] as const;
export type Platform = (typeof PLATFORMS)[number];
export const JOB_STATUSES = [
  'applied',
  'phone_screen',
  'early_interviews',
  'final_interviews',
  'offer',
  'rejected_after_interview',
  'rejected_ignored',
  'not_interested',
] as const;
export type JobStatus = (typeof JOB_STATUSES)[number];
export const ACTIVE_STATUSES: readonly JobStatus[] = JOB_STATUSES.slice(0, 5);
export const SENIORITY_LEVELS = [
  'entry',
  'mid',
  'senior',
  'lead',
  'manager',
  'director',
  'executive',
] as const;
export type SeniorityLevel = (typeof SENIORITY_LEVELS)[number];
export const RUN_STATUSES = [
  'queued',
  'running',
  'stopping',
  'stopped',
  'finished',
  'failed',
] as const;
export type RunStatus = (typeof RUN_STATUSES)[number];
export const ACTIVE_RUN_STATUSES: readonly RunStatus[] = ['queued', 'running', 'stopping'];
export const BOARD_STATUSES = ['succeeded', 'incomplete', 'failed'] as const;
export type BoardStatus = (typeof BOARD_STATUSES)[number];
export const JOB_SORTS = [
  'score',
  'title',
  'company',
  'location',
  'salary',
  'posted',
  'status',
] as const;
export type JobSort = (typeof JOB_SORTS)[number];
export type SortDirection = 'asc' | 'desc';
export const DEFAULT_JOB_SORT: JobSort = 'score';
export const DEFAULT_SORT_DIRECTION: SortDirection = 'desc';
export const MAX_SCORE = 100;
export const PAGE_SIZE = 50;
export const DEFAULT_MIN_SCORE = 20;
export const DEFAULT_MAX_POSTING_AGE_DAYS = 90;
export const MAX_POSTING_AGE_DAYS = 365;
export const PROFILE_TEXT_MAX_LENGTH = 4000;
export const DEFAULT_SALARY_CURRENCY = 'USD';
export const USERNAME_MIN_LENGTH = 3;
export const USERNAME_MAX_LENGTH = 30;
export const USERNAME_PATTERN = '[A-Za-z0-9_\\-]+';
export const PASSWORD_MIN_LENGTH = 8;

export interface SitePasswordRequest {
  password: string;
}

export interface SiteAccess {
  has_access: boolean;
}

export interface User {
  id: string;
  email: string;
  username: string;
  is_admin: boolean;
  has_confirmed_profile: boolean;
}
export interface SignupRequest {
  email: string;
  username: string;
  password: string;
}
export interface LoginRequest {
  identifier: string;
  password: string;
}
export interface ForgotPasswordRequest {
  email: string;
}
export interface ResetPasswordRequest {
  token: string;
  password: string;
}
export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}

export interface ProfileFields {
  target_titles: string[];
  title_keywords: string[];
  excluded_title_words: string[];
  remote_only: boolean;
  max_posting_age_days: number;
  avoided_companies: string[];
  preferred_industries: string[];
  skills: string[];
  seniority_levels: SeniorityLevel[];
  years_experience: number | null;
  summary: string | null;
  wants: string | null;
  avoids: string | null;
  home_location: string | null;
  salary_min: number | null;
  salary_target: number | null;
  salary_currency: string;
}
export interface Preset extends ProfileFields {
  id: number;
  name: string;
  // 0 means that the preset covers every company.
  company_count: number;
}
export const MIN_RADIUS_MILES = 1;
export const MAX_RADIUS_MILES = 500;
export const DEFAULT_RADIUS_MILES = 30;
export interface DistanceFields {
  zip_code: string | null;
  radius_miles: number | null;
  include_remote: boolean;
}
export interface Profile extends ProfileFields, DistanceFields {
  preset_id: number | null;
  version: number;
  has_resume: boolean;
  confirmed_at: string | null;
  updated_at: string | null;
}
export type ProfileDraftRequest = { file: File; text?: never } | { text: string; file?: never };
export interface RescoreResponse {
  queued: number;
}

export interface JobListItem {
  id: number;
  url: string;
  title: string;
  company_name: string;
  location: string | null;
  distance_miles: number | null;
  is_remote: boolean | null;
  salary: string | null;
  posted_at: string | null;
  first_seen_at: string;
  score: number | null;
  category_points: CategoryPoints | null;
  status: JobStatus | null;
  is_closed: boolean;
  is_hidden: boolean;
  notes: string;
}
export interface CategoryPoints {
  role_fit: number;
  salary: number | null;
  company: number | null;
  location: number | null;
  seniority: number | null;
}
export interface JobDetail extends JobListItem {
  department: string | null;
  description: string | null;
  summary: string | null;
  green_flags: string[];
  red_flags: string[];
  quick_score: number | null;
  quick_reason: string | null;
  graded_at: string | null;
  applied_on: string | null;
}
export interface JobQuery {
  search?: string;
  status?: JobStatus;
  active_only?: boolean;
  min_score?: number;
  remote_only?: boolean;
  posted_within_days?: number;
  show_closed?: boolean;
  show_hidden?: boolean;
  sort?: JobSort;
  direction?: SortDirection;
  page?: number;
}
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
export type JobPage = Page<JobListItem>;
export interface JobUpdate {
  status?: JobStatus | null;
  applied_on?: string | null;
  notes?: string;
  is_hidden?: boolean;
  local_date?: string;
}
// Counts cover only the jobs of the latest scoring run.
export interface MatchProgress {
  started_at: string;
  finished_at: string | null;
  total: number;
  checked: number;
  graded: number;
  rejected: number;
  failed: number;
}
export interface JobSummary {
  total_scored: number;
  active_applications: number;
  waiting: number;
  is_matching: boolean;
  // Null before the first run.
  run: MatchProgress | null;
}
export interface Company {
  id: number;
  name: string;
  platform: Platform;
  board_id: string;
  host: string | null;
  careers_url: string | null;
  home_zip: string | null;
  is_active: boolean;
  preset_ids: number[];
  last_run: BoardResult | null;
}
export interface BoardResult {
  company_id: number;
  company_name: string;
  status: BoardStatus;
  jobs_found: number;
  jobs_new: number;
  jobs_closed: number;
  duration_ms: number;
  error: string | null;
  finished_at: string;
}
export interface Run {
  id: number;
  // Null when the run covers every company.
  preset_id: number | null;
  trigger: 'schedule' | 'manual';
  status: RunStatus;
  started_at: string | null;
  finished_at: string | null;
  boards_total: number;
  boards_done: number;
  boards_failed: number;
  jobs_found: number;
  jobs_new: number;
  jobs_closed: number;
  error: string | null;
}
export interface CompanyCreate {
  name: string;
  platform: Platform;
  board_id: string;
  host?: string | null;
  careers_url?: string | null;
  home_zip?: string | null;
  preset_ids?: number[];
}
export interface CompanyUpdate extends Partial<CompanyCreate> {
  is_active?: boolean;
}
export interface CompanyFilterValues {
  search?: string;
  platform?: Platform;
  is_active?: boolean;
}
export interface PresetCompaniesChange extends CompanyFilterValues {
  on_preset: boolean;
}
export interface CompanyQuery extends CompanyFilterValues {
  preset_id?: number;
  // False finds the companies that are not on the preset.
  on_preset?: boolean;
  page?: number;
}
export type CompanyPage = Page<Company>;
export interface CompanyTestResponse {
  jobs_found: number;
  is_complete: boolean;
  sample_titles: string[];
  error: string | null;
}
export type RunPage = Page<Run>;
export interface RunQuery {
  page?: number;
}
export interface RunDetail {
  run: Run;
  boards: BoardResult[];
}
