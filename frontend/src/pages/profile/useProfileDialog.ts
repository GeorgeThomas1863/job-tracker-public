import { makeFlagUrl, useUrlFlag } from '../../hooks/useUrlFlag';

const PROFILE_FLAG = 'profile';
export const PROFILE_URL = makeFlagUrl('/jobs', PROFILE_FLAG);

export function useProfileDialog() {
  return useUrlFlag(PROFILE_FLAG);
}
