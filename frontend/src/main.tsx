import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { createBrowserRouter } from 'react-router';
import { RouterProvider } from 'react-router/dom';
import { ApiError } from './api/client';
import { AppRoutes } from './routes';
import './styles/base.css';

const MAX_RETRIES = 2;
const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: shouldRetry } },
});
// A data router, because only it can block navigation away from unsaved changes.
const router = createBrowserRouter([{ path: '*', element: <AppRoutes /> }]);
const root = document.getElementById('root');
if (!root) throw new Error('Missing application root');

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);

function shouldRetry(failures: number, error: Error): boolean {
  const isRefused = error instanceof ApiError && error.status < 500;
  return !isRefused && failures < MAX_RETRIES;
}
