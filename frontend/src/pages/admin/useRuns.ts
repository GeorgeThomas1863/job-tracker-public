import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { request } from '../../api/client';
import { ACTIVE_RUN_STATUSES, type Run, type RunDetail, type RunPage } from '../../api/types';

const RUN_REFRESH_MS = 3000;
const RUNS_PATH = '/admin/runs';
const RUNS_KEY = 'runs';
const RUN_KEY = 'run';

// A watched list keeps refreshing, so a run that someone else starts shows up.
export function useRuns(page: number, { isWatched = false } = {}) {
  return useQuery({
    queryKey: [RUNS_KEY, page],
    queryFn: ({ signal }) => request<RunPage>(RUNS_PATH, { query: { page }, signal }),
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      isWatched || findActiveRun(query.state.data?.items) ? RUN_REFRESH_MS : false,
  });
}

export function useRunDetail(id: string) {
  return useQuery({
    queryKey: [RUN_KEY, id],
    queryFn: ({ signal }) => request<RunDetail>(`${RUNS_PATH}/${id}`, { signal }),
    refetchInterval: (query) =>
      query.state.data && isRunActive(query.state.data.run) ? RUN_REFRESH_MS : false,
  });
}

export function useStartRun(presetId: number | null) {
  return useRunCommand(RUNS_PATH, { preset_id: presetId });
}

export function useStopRun(id: number) {
  return useRunCommand(`${RUNS_PATH}/${id}/stop`);
}

export function findActiveRun(runs: Run[] = []): Run | undefined {
  return runs.find(isRunActive);
}

export function isRunActive(run: Run): boolean {
  return ACTIVE_RUN_STATUSES.includes(run.status);
}

function useRunCommand(path: string, body?: { preset_id: number | null }) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => request<Run>(path, { method: 'POST', body }),
    // A refusal means the screen is stale, so failures refetch too.
    onSettled: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: [RUNS_KEY] }),
        client.invalidateQueries({ queryKey: [RUN_KEY] }),
      ]),
  });
}
