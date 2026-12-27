import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { QueryClientProvider } from '@tanstack/react-query';
import { createBrowserRouter } from 'react-router';
import { RouterProvider } from 'react-router/dom';
import { SitePasswordGate } from './pages/sitePassword/SitePasswordGate';
import { createQueryClient } from './queryClient';
import { AppRoutes } from './routes';
import './styles/base.css';

const queryClient = createQueryClient();
// A data router, because only it can block navigation away from unsaved changes.
const router = createBrowserRouter([{ path: '*', element: <AppRoutes /> }]);
const root = document.getElementById('root');
if (!root) throw new Error('Missing application root');

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <SitePasswordGate>
        <RouterProvider router={router} />
      </SitePasswordGate>
    </QueryClientProvider>
  </StrictMode>,
);
