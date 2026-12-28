import { act, screen } from '@testing-library/react';
import { QueryClient } from '@tanstack/react-query';
import { AppRoutes } from '../routes';
import { renderApp } from '../test/render';
import { countCalls, fakeApi, type FakeReply } from '../test/fakeApi';
import { CONFIRMED_PROFILE, LOGGED_OUT, makeUser } from '../test/builders';
import { CURRENT_USER_QUERY_KEY } from './useCurrentUser';

const USER = makeUser();

test('sends logged-out users to login', async () => {
  fakeApi([LOGGED_OUT]);
  renderApp(<AppRoutes />, { route: '/jobs' });
  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeVisible();
});

test('sends users without a confirmed profile to profile', async () => {
  fakeApi([{ path: '/api/auth/me', body: { ...USER, has_confirmed_profile: false } }]);
  renderApp(<AppRoutes />, { route: '/jobs' });
  expect(await screen.findByRole('heading', { name: 'Profile' })).toBeVisible();
});

test('allows unverified users and resends verification from the banner', async () => {
  const fetch = fakeApi([
    { path: '/api/auth/me', body: { ...USER, is_verified: false } },
    { path: '/api/auth/resend-verification', method: 'POST', status: 204 },
  ]);
  const { user } = renderApp(<AppRoutes />, { route: '/jobs' });
  expect(await screen.findByRole('heading', { name: 'Jobs' })).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Resend verification email' }));
  expect(await screen.findByText('Verification email sent.')).toBeVisible();
  expect(countCalls(fetch, '/api/auth/resend-verification')).toBe(1);
});

test('redirects logged-in users away from login', async () => {
  fakeApi([{ path: '/api/auth/me', body: USER }]);
  renderApp(<AppRoutes />, { route: '/login' });
  expect(await screen.findByRole('heading', { name: 'Jobs' })).toBeVisible();
});

test('blocks non-admins and hides admin navigation', async () => {
  fakeApi([{ path: '/api/auth/me', body: USER }]);
  renderApp(<AppRoutes />, { route: '/admin/runs' });
  expect(await screen.findByRole('heading', { name: 'Access denied' })).toBeVisible();
  expect(screen.queryByRole('link', { name: 'Companies' })).not.toBeInTheDocument();
});

test('lets admins open run details', async () => {
  fakeApi([{ path: '/api/auth/me', body: { ...USER, is_admin: true } }]);
  renderApp(<AppRoutes />, { route: '/admin/runs/42' });
  expect(await screen.findByRole('heading', { name: 'Run details' })).toBeVisible();
  expect(screen.getByRole('link', { name: 'Companies' })).toBeVisible();
});

test('reports session server failures instead of pretending the user logged out', async () => {
  fakeApi([{ path: '/api/auth/me', status: 500, body: { detail: 'Service unavailable' } }]);
  renderApp(<AppRoutes />, { route: '/jobs' });
  expect(await screen.findByRole('alert')).toHaveTextContent('Service unavailable');
  expect(screen.queryByRole('heading', { name: 'Log in' })).not.toBeInTheDocument();
});

test('keeps a half-filled form when a background session check fails', async () => {
  const session: FakeReply = { path: '/api/auth/me', body: USER };
  fakeApi([
    session,
    { path: '/api/profile', body: CONFIRMED_PROFILE },
    { path: '/api/presets', body: [] },
  ]);
  const { user, queryClient } = renderApp(<AppRoutes />, { route: '/profile' });
  await user.type(await screen.findByLabelText('Summary'), 'Not saved yet');
  session.status = 500;
  await queryClient.invalidateQueries({ queryKey: CURRENT_USER_QUERY_KEY });
  expect(screen.getByLabelText('Summary')).toHaveValue('Not saved yet');
});

test.each([
  ['after the first session expired', [null]],
  ['when another tab switched accounts', []],
])('drops the first user’s cached jobs %s', async (_case, between) => {
  fakeApi([{ path: '/api/auth/me', body: USER }]);
  const queryClient = new QueryClient();
  queryClient.setQueryData(['jobs'], ['a job only the first user may see']);
  renderApp(<AppRoutes />, { route: '/admin/runs', queryClient });
  await screen.findByRole('heading', { name: 'Access denied' });
  for (const next of [...between, { ...USER, id: 'user-2' }]) {
    act(() => void queryClient.setQueryData(CURRENT_USER_QUERY_KEY, next));
  }
  expect(queryClient.getQueryData(['jobs'])).toBeUndefined();
});
