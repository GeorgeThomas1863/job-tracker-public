import { screen } from '@testing-library/react';
import { createQueryClient } from '../../queryClient';
import { AppRoutes } from '../../routes';
import { LOGGED_OUT, makeUser } from '../../test/builders';
import { fakeApi, readSentBody, type FakeReply } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import { SitePasswordGate } from './SitePasswordGate';

const PASSWORD_LABEL = 'Welcome to the Job Scraper 3000';
const CLOSED: FakeReply = { path: '/api/site-access', body: { has_access: false } };

function renderSite(route = '/login') {
  return renderApp(
    <SitePasswordGate>
      <AppRoutes />
    </SitePasswordGate>,
    { route, queryClient: createQueryClient() },
  );
}

async function submitPassword(reply: FakeReply) {
  const fetch = fakeApi([CLOSED, LOGGED_OUT, { ...reply, method: 'POST' }]);
  const { user } = renderSite();
  await user.type(await screen.findByLabelText(PASSWORD_LABEL), 'secret{Enter}');
  return { fetch, user };
}

test('asks for the site password first, with nothing typed in', async () => {
  fakeApi([CLOSED]);
  renderSite();
  expect(await screen.findByLabelText(PASSWORD_LABEL)).toHaveValue('');
  expect(screen.queryByRole('heading', { name: 'Log in' })).not.toBeInTheDocument();
});

test('the right password leads to the page that was asked for', async () => {
  const { fetch } = await submitPassword({ path: '/api/site-access', body: { has_access: true } });
  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeVisible();
  expect(readSentBody(fetch, 'POST')).toEqual({ password: 'secret' });
});

test('a wrong password shows the login fail page, which leads back', async () => {
  const { user } = await submitPassword({
    path: '/api/site-access',
    status: 401,
    body: { detail: 'Wrong site password' },
  });
  await user.click(await screen.findByRole('button', { name: 'LOGIN FAIL' }));
  expect(screen.getByLabelText(PASSWORD_LABEL)).toHaveValue('');
});

test('too many tries says so', async () => {
  await submitPassword({
    path: '/api/site-access',
    status: 429,
    body: { detail: 'Too many attempts. Try again later.' },
  });
  expect(await screen.findByRole('alert')).toHaveTextContent('Too many attempts');
});

test('the eye button shows and hides the password', async () => {
  fakeApi([CLOSED]);
  const { user } = renderSite();
  const input = await screen.findByLabelText(PASSWORD_LABEL);
  await user.click(screen.getByRole('button', { name: 'Show password' }));
  expect(input).toHaveAttribute('type', 'text');
  await user.click(screen.getByRole('button', { name: 'Hide password' }));
  expect(input).toHaveAttribute('type', 'password');
});

test('asks again once access has ended', async () => {
  fakeApi([
    { path: '/api/site-access', body: { has_access: true } },
    { path: '/api/auth/me', status: 403, body: { detail: 'Site password required' } },
  ]);
  renderSite('/jobs');
  expect(await screen.findByLabelText(PASSWORD_LABEL)).toBeVisible();
});

test('logging out of an account does not ask for the site password again', async () => {
  fakeApi([
    { path: '/api/site-access', body: { has_access: true } },
    { path: '/api/auth/me', body: makeUser() },
    { path: '/api/auth/logout', method: 'POST', status: 204 },
  ]);
  const { user, queryClient } = renderSite('/account');
  const [menuButton] = await screen.findAllByRole('button', { name: 'Log out' });
  await user.click(menuButton!);
  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeVisible();
  expect(queryClient.getQueryData(['site-access'])).toEqual({ has_access: true });
});
