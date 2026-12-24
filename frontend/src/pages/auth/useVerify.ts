import { useEffect } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { request } from '../../api/client';
import { RUN_ONCE_OPTIONS } from '../../api/runOnceOptions';
import { CURRENT_USER_QUERY_KEY } from '../../session/useCurrentUser';

export function useVerify(token: string | null) {
  const queryClient = useQueryClient();
  const verification = useQuery({
    queryKey: ['verify-email', token],
    queryFn: () => verifyEmail(token),
    enabled: Boolean(token),
    ...RUN_ONCE_OPTIONS,
  });
  useEffect(() => {
    if (verification.isSuccess)
      void queryClient.invalidateQueries({ queryKey: CURRENT_USER_QUERY_KEY });
  }, [queryClient, verification.isSuccess]);
  return verification;
}

async function verifyEmail(token: string | null): Promise<true> {
  await request<void>('/auth/verify', { method: 'POST', body: { token } });
  return true;
}
