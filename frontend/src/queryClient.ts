import { MutationCache, QueryCache, QueryClient } from '@tanstack/react-query';
import { ApiError } from './api/client';
import { closeSiteWhenAccessEnds } from './pages/sitePassword/useSiteAccess';

const MAX_RETRIES = 2;

export function createQueryClient(): QueryClient {
  const onError = (error: Error) => closeSiteWhenAccessEnds(queryClient, error);
  const queryClient: QueryClient = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: { queries: { retry: shouldRetry } },
  });
  return queryClient;
}

function shouldRetry(failures: number, error: Error): boolean {
  const isRefused = error instanceof ApiError && error.status < 500;
  return !isRefused && failures < MAX_RETRIES;
}
