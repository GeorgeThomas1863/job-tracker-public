import type { ReactElement } from 'react';
import { screen } from '@testing-library/react';
import { Route, Routes } from 'react-router';
import { LOGGED_OUT, makeUser } from '../../test/builders';
import { fakeApi } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import ForgotPasswordPage from './ForgotPasswordPage';
import LoginPage from './LoginPage';
import ResetPasswordPage from './ResetPasswordPage';
import SignupPage from './SignupPage';

const USER = makeUser({ has_confirmed_profile: false });

function renderPage(page: ReactElement, route = '/start') {
  return renderApp(
    <Routes>
      <Route path="/start" element={page} />
      <Route path="/jobs" element={<h1>Job list</h1>} />
    </Routes>,
    { route },
  );
}

async function submitSignup() {
  const { user, router } = renderPage(<SignupPage />);
  await user.type(screen.getByLabelText('Email'), 'user@example.test');
  await user.type(screen.getByLabelText('Username'), 'reader');
  await user.type(screen.getByLabelText('Password'), 'long enough password');
  await user.click(screen.getByRole('button', { name: 'Sign up' }));
  return router;
}

async function submitLogin() {
  const { user } = renderPage(<LoginPage />);
  await user.type(screen.getByLabelText('Email or username'), 'reader');
  await user.type(screen.getByLabelText('Password'), 'long enough password');
  await user.click(screen.getByRole('button', { name: 'Log in' }));
}

test('signing up opens the profile popup over the job list', async () => {
  fakeApi([{ path: '/api/auth/signup', method: 'POST', status: 201, body: USER }]);
  const router = await submitSignup();
  expect(await screen.findByRole('heading', { name: 'Job list' })).toBeVisible();
  expect(router.state.location.search).toBe('?profile=open');
});

test('signing up with a taken email says so', async () => {
  fakeApi([
    {
      path: '/api/auth/signup',
      method: 'POST',
      status: 409,
      body: { detail: 'That email is already used' },
    },
  ]);
  await submitSignup();
  expect(await screen.findByRole('alert')).toHaveTextContent('That email is already used');
});

test('the eye button shows and hides the sign-up password', async () => {
  const { user } = renderPage(<SignupPage />);
  const input = screen.getByLabelText('Password');
  await user.click(screen.getByRole('button', { name: 'Show password' }));
  expect(input).toHaveAttribute('type', 'text');
  await user.click(screen.getByRole('button', { name: 'Hide password' }));
  expect(input).toHaveAttribute('type', 'password');
});

test('logging in with a confirmed profile leads to the job list', async () => {
  fakeApi([
    { path: '/api/auth/login', method: 'POST', body: { ...USER, has_confirmed_profile: true } },
  ]);
  await submitLogin();
  expect(await screen.findByRole('heading', { name: 'Job list' })).toBeVisible();
});

test('a wrong password is explained beside the login form', async () => {
  fakeApi([
    {
      path: '/api/auth/login',
      method: 'POST',
      status: 401,
      body: { detail: 'Wrong email, username or password' },
    },
  ]);
  await submitLogin();
  expect(await screen.findByRole('alert')).toHaveTextContent('Wrong email, username or password');
});

test.each([
  { status: 204, outcome: 'If an account uses that email, a reset link is on its way.' },
  { status: 429, outcome: 'Too many tries' },
])('asking for a reset link with reply $status shows the outcome', async ({ status, outcome }) => {
  fakeApi([
    {
      path: '/api/auth/forgot-password',
      method: 'POST',
      status,
      body: { detail: 'Too many tries' },
    },
  ]);
  const { user } = renderPage(<ForgotPasswordPage />);
  await user.type(screen.getByLabelText('Email'), 'user@example.test');
  await user.click(screen.getByRole('button', { name: 'Send reset link' }));
  expect(await screen.findByText(outcome)).toBeVisible();
});

test.each([
  { status: 204, outcome: 'Password changed. Log in with your new password.' },
  { status: 422, outcome: 'This link has expired' },
])('resetting a password with reply $status shows the outcome', async ({ status, outcome }) => {
  fakeApi([
    LOGGED_OUT,
    {
      path: '/api/auth/reset-password',
      method: 'POST',
      status,
      body: { detail: 'This link has expired' },
    },
  ]);
  const { user } = renderPage(<ResetPasswordPage />, '/start?token=abc');
  await user.type(screen.getByLabelText('New password'), 'long enough password');
  await user.click(screen.getByRole('button', { name: 'Reset password' }));
  expect(await screen.findByText(outcome)).toBeVisible();
});
