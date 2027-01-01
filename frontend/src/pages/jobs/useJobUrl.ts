import { useSearchParams } from 'react-router';
import {
  DEFAULT_JOB_SORT,
  DEFAULT_MIN_SCORE,
  DEFAULT_SORT_DIRECTION,
  MAX_SCORE,
  JOB_SORTS,
  JOB_STATUSES,
  type JobQuery,
  type JobSort,
  type SortDirection,
} from '../../api/types';

export type JobView = 'jobs' | 'applications';
export type JobFilterValues = Pick<
  JobQuery,
  | 'search'
  | 'status'
  | 'min_score'
  | 'remote_only'
  | 'posted_within_days'
  | 'show_closed'
  | 'show_hidden'
>;
export const POSTED_WITHIN_DAYS: readonly number[] = [7, 30];

const NO_FILTERS: Record<keyof JobFilterValues | 'page', undefined> = {
  search: undefined,
  status: undefined,
  min_score: undefined,
  remote_only: undefined,
  posted_within_days: undefined,
  show_closed: undefined,
  show_hidden: undefined,
  page: undefined,
};

type UrlChanges = Record<string, string | number | boolean | undefined>;

export function useJobUrl(view: JobView) {
  const [params, setParams] = useSearchParams();

  function write(changes: UrlChanges, replace = false) {
    setParams(applyChanges(params, changes), { replace });
  }

  return {
    query: readJobQuery(params, view),
    openJobId: readPositiveInteger(params.get('job')),
    setFilters: (changes: JobFilterValues) =>
      write({ ...changes, page: undefined }, 'search' in changes),
    clearFilters: () => write(NO_FILTERS),
    setSort: (sort: JobSort, direction: SortDirection) =>
      write({ sort, direction, page: undefined }),
    setPage: (page: number) => write({ page }),
    resetPage: () => write({ page: undefined }, true),
    openJob: (job: number) => write({ job }),
    closeJob: () => write({ job: undefined }, true),
  };
}

// The applications view has no score or closed filter, so those never count there.
export function countActiveFilters(view: JobView, query: JobQuery): number {
  const applications = view === 'applications';
  const active = [
    query.search,
    query.status,
    !applications && query.min_score !== DEFAULT_MIN_SCORE,
    query.posted_within_days,
    query.remote_only,
    !applications && query.show_closed,
    query.show_hidden,
  ];
  let count = 0;
  for (const value of active) if (value) count += 1;
  return count;
}

function readJobQuery(params: URLSearchParams, view: JobView): JobQuery {
  const applications = view === 'applications';
  const posted = Number(params.get('posted_within_days'));
  return {
    search: params.get('search') || undefined,
    status: JOB_STATUSES.find((status) => status === params.get('status')),
    min_score: applications ? 0 : readMinScore(params.get('min_score')),
    active_only: applications || undefined,
    remote_only: params.get('remote_only') === 'true' || undefined,
    posted_within_days: POSTED_WITHIN_DAYS.includes(posted) ? posted : undefined,
    show_closed: params.get('show_closed') === 'true' || undefined,
    show_hidden: params.get('show_hidden') === 'true' || undefined,
    sort: JOB_SORTS.find((sort) => sort === params.get('sort')) ?? DEFAULT_JOB_SORT,
    direction: params.get('direction') === 'asc' ? 'asc' : DEFAULT_SORT_DIRECTION,
    page: readPositiveInteger(params.get('page')) ?? 1,
  };
}

function readMinScore(value: string | null): number {
  const score = Number(value || DEFAULT_MIN_SCORE);
  return Number.isFinite(score) ? Math.min(MAX_SCORE, Math.max(0, score)) : DEFAULT_MIN_SCORE;
}

function readPositiveInteger(value: string | null): number | null {
  const number = Number(value);
  return Number.isInteger(number) && number > 0 ? number : null;
}

function applyChanges(params: URLSearchParams, changes: UrlChanges): URLSearchParams {
  const next = new URLSearchParams(params);
  for (const [key, value] of Object.entries(changes)) {
    if (value === undefined || value === '' || value === false) next.delete(key);
    else next.set(key, String(value));
  }
  return next;
}
