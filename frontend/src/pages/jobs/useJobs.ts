import { useEffect, useRef } from 'react';
import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from '@tanstack/react-query';
import { request } from '../../api/client';
import type { JobDetail, JobPage, JobQuery, JobSummary, JobUpdate } from '../../api/types';

const SUMMARY_REFRESH_MS = 5000;
const JOBS_PATH = '/jobs';
const JOBS_KEY = 'jobs';
const JOB_KEY = 'job';
export const JOB_SUMMARY_KEY = 'job-summary';

export function useJobList(query: JobQuery) {
  return useQuery({
    queryKey: [JOBS_KEY, query],
    queryFn: ({ signal }) => request<JobPage>(JOBS_PATH, { query, signal }),
    placeholderData: keepPreviousData,
  });
}

export async function refreshJobs(client: QueryClient) {
  await Promise.all([
    client.invalidateQueries({ queryKey: [JOBS_KEY] }),
    client.invalidateQueries({ queryKey: [JOB_KEY] }),
    client.invalidateQueries({ queryKey: [JOB_SUMMARY_KEY] }),
  ]);
}

// A watched summary keeps refreshing, so scoring that starts by itself shows up.
export function useJobSummary({ isWatched = false } = {}) {
  return useQuery({
    queryKey: [JOB_SUMMARY_KEY],
    queryFn: ({ signal }) => request<JobSummary>(`${JOBS_PATH}/summary`, { signal }),
    refetchInterval: (query) =>
      isWatched || query.state.data?.is_matching ? SUMMARY_REFRESH_MS : false,
  });
}

export function useRefreshListOnScoring(summary: JobSummary | undefined) {
  const client = useQueryClient();
  const previous = useRef(summary);
  useEffect(() => {
    const before = previous.current;
    previous.current = summary;
    if (!before || !summary) return;
    const scoredMore = summary.total_scored !== before.total_scored;
    const finished = before.is_matching && !summary.is_matching;
    if (scoredMore || finished) void client.invalidateQueries({ queryKey: [JOBS_KEY] });
  }, [client, summary]);
}

export function useJobDetail(id: number) {
  return useQuery({
    queryKey: [JOB_KEY, id],
    queryFn: ({ signal }) => request<JobDetail>(`${JOBS_PATH}/${id}`, { signal }),
  });
}

// Stays pending until the list is fresh, so callers can show `variables` meanwhile and fall back to the old value on failure.
export function useUpdateJob(id: number) {
  const client = useQueryClient();
  return useMutation({
    scope: { id: `job-${id}` },
    mutationFn: (changes: JobUpdate) =>
      request<JobDetail>(`${JOBS_PATH}/${id}`, { method: 'PATCH', body: changes }),
    onSuccess: async (job) => {
      client.setQueryData([JOB_KEY, id], job);
      await Promise.all([
        client.invalidateQueries({ queryKey: [JOBS_KEY] }),
        client.invalidateQueries({ queryKey: [JOB_SUMMARY_KEY] }),
      ]);
    },
  });
}
