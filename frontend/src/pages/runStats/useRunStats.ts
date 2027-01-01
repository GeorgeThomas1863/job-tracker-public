import { makeFlagUrl, useUrlFlag } from '../../hooks/useUrlFlag';

const RUN_STATS_FLAG = 'stats';
export const RUN_STATS_URL = makeFlagUrl('/jobs', RUN_STATS_FLAG);

export function useRunStats() {
  return useUrlFlag(RUN_STATS_FLAG);
}
