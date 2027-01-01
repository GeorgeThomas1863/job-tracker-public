import { act, screen } from '@testing-library/react';
import { QueryClient } from '@tanstack/react-query';
import { AppRoutes } from '../routes';
import { CONFIRMED_PROFILE, makeUser } from '../test/builders';
import { countCalls, fakeApi } from '../test/fakeApi';
import { renderApp } from '../test/render';

const USER = makeUser();

function fakeSession(logoutStatus = 204) {
  return fakeApi([
    { path: '/api/auth/me', body: USER },
    { path: '/api/profile', body: CONFIRMED_PROFILE },
    { path: '/api/presets', body: [] },
    {
      path: '/api/auth/logout',
      method: 'POST',
      status: logoutStatus,
      body: { detail: 'Service unavailable' },
    },
  ]);
}

test('logging out clears every cached answer', async () => {
  const fetch = fakeSession();
  // Keeps unwatched data cached, unlike the default test client.
  const queryClient = new QueryClient();
  queryClient.setQueryData(['jobs'], ['a job only this user may see']);
  const { user } = renderApp(<AppRoutes />, { route: '/account', queryClient });
  const [, pageButton] = await screen.findAllByRole('button', { name: 'Log out' });
  await user.click(pageButton!);
  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeVisible();
  expect(queryClient.getQueryData(['jobs'])).toBeUndefined();
  expect(countCalls(fetch, '/api/auth/logout')).toBe(1);
});

test('logging out asks before dropping unsaved changes', async () => {
  const fetch = fakeSession();
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
  const { user, router } = renderApp(<AppRoutes />, {
    route: '/account?profile=open',
    queryClient: new QueryClient(),
  });
  const logOut = () => act(() => router.navigate('/logout', { state: { fromApp: true } }));
  await user.type(await screen.findByLabelText('Summary'), 'Not saved yet');
  await logOut();
  expect(screen.getByLabelText('Summary')).toHaveValue('Not saved yet');
  expect(countCalls(fetch, '/api/auth/logout')).toBe(0);
  confirm.mockReturnValue(true);
  await logOut();
  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeVisible();
  expect(countCalls(fetch, '/api/auth/logout')).toBe(1);
});

test('a failed logout says why', async () => {
  fakeSession(500);
  const { user } = renderApp(<AppRoutes />, { route: '/account' });
  const [menuButton] = await screen.findAllByRole('button', { name: 'Log out' });
  await user.click(menuButton!);
  expect(await screen.findByRole('alert')).toHaveTextContent('Service unavailable');
});
