import { useEffect } from 'react';
import { useQueryClient, type QueryClient } from '@tanstack/react-query';
import { SITE_ACCESS_QUERY_KEY } from '../pages/sitePassword/useSiteAccess';
import { CURRENT_USER_QUERY_KEY, readCurrentUserId } from './useCurrentUser';

// Watches the cache itself, so old answers are gone before any screen renders for the next user.
export function useClearCacheOnUserChange() {
  const queryClient = useQueryClient();
  useEffect(() => {
    let userId = readCurrentUserId(queryClient);
    return queryClient.getQueryCache().subscribe(() => {
      const previousId = userId;
      userId = readCurrentUserId(queryClient);
      if (previousId && previousId !== userId) removeUserData(queryClient);
    });
  }, [queryClient]);
}

const KEPT_QUERIES: unknown[] = [CURRENT_USER_QUERY_KEY[0], SITE_ACCESS_QUERY_KEY[0]];

function removeUserData(queryClient: QueryClient) {
  queryClient.removeQueries({
    predicate: (query) => !KEPT_QUERIES.includes(query.queryKey[0]),
  });
}
