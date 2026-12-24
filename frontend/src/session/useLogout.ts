import { useCallback, useEffect } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useLocation, useNavigate } from 'react-router';
import { request } from '../api/client';
import { RUN_ONCE_OPTIONS } from '../api/runOnceOptions';
import { CURRENT_USER_QUERY_KEY } from './useCurrentUser';

// Logging out is a navigation first, so a page with unsaved changes can stop it before the session ends.
export function useLogout() {
  const navigate = useNavigate();
  return useCallback(() => void navigate('/logout', { state: { fromApp: true } }), [navigate]);
}

export function useEndSession() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { key, state } = useLocation();
  const logout = useQuery({
    queryKey: ['logout', key],
    queryFn: endSession,
    enabled: Boolean(state),
    ...RUN_ONCE_OPTIONS,
  });
  useEffect(() => {
    if (!logout.isSuccess) return;
    queryClient.setQueryData(CURRENT_USER_QUERY_KEY, null);
    void navigate('/login', { replace: true });
  }, [logout.isSuccess, queryClient, navigate]);
  return { error: logout.error, wasRequested: Boolean(state) };
}

async function endSession(): Promise<true> {
  await request<void>('/auth/logout', { method: 'POST' });
  return true;
}
