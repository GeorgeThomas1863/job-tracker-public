import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query';
import { ApiError, request } from '../../api/client';
import type { SiteAccess, SitePasswordRequest } from '../../api/types';

export const SITE_ACCESS_QUERY_KEY = ['site-access'] as const;
const SITE_PASSWORD_REQUIRED = 'Site password required';

export function useSiteAccess() {
  return useQuery({
    queryKey: SITE_ACCESS_QUERY_KEY,
    queryFn: ({ signal }) => request<SiteAccess>('/site-access', { signal }),
    staleTime: Infinity,
  });
}

export function useEnterSitePassword() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: SitePasswordRequest) =>
      request<SiteAccess>('/site-access', { method: 'POST', body }),
    onSuccess: (access) => queryClient.setQueryData(SITE_ACCESS_QUERY_KEY, access),
  });
}

export function closeSiteWhenAccessEnds(queryClient: QueryClient, error: Error) {
  if (!(error instanceof ApiError) || error.detail !== SITE_PASSWORD_REQUIRED) return;
  queryClient.setQueryData<SiteAccess>(SITE_ACCESS_QUERY_KEY, { has_access: false });
}
