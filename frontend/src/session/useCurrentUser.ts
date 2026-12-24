import { useQuery, type QueryClient } from '@tanstack/react-query';
import { ApiError, request } from '../api/client';
import type { User } from '../api/types';

export const CURRENT_USER_QUERY_KEY = ['current-user'] as const;

export function useCurrentUser() {
  return useQuery({
    queryKey: CURRENT_USER_QUERY_KEY,
    queryFn: fetchCurrentUser,
    retry: false,
    staleTime: 30_000,
  });
}

export function readCurrentUserId(queryClient: QueryClient): string | undefined {
  return queryClient.getQueryData<User | null>(CURRENT_USER_QUERY_KEY)?.id;
}

async function fetchCurrentUser({ signal }: { signal: AbortSignal }): Promise<User | null> {
  try {
    return await request<User>('/auth/me', { signal });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}
