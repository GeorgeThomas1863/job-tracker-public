// For a request that must be sent once. A query, not a mutation: the query cache sends one request
// per key even when React runs effects twice.
export const RUN_ONCE_OPTIONS = {
  retry: false,
  retryOnMount: false,
  staleTime: Infinity,
  refetchOnWindowFocus: false,
  refetchOnReconnect: false,
} as const;
