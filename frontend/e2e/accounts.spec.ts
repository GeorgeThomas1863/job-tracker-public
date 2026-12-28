import type { APIRequestContext, Page } from '@playwright/test';
import { makeAccount, postApi, readEmailLink } from './support/accounts';
import { APP_URL, DEMO_PASSWORD } from './support/env';
import { logOut, submitLogin } from './support/pages';
import { expect, test } from './support/test';

test('a new user verifies the printed link and reaches profile setup (AC-1)', async ({ page }) => {
  const account = makeAccount();
  await page.goto('/signup');
  await page.getByLabel('Email').fill(account.email);
  await page.getByLabel('Username').fill(account.username);
  await page.getByLabel('Password').fill(account.password);
  await page.getByRole('button', { name: 'Sign up' }).click();
  await expect(page.getByRole('heading', { name: 'Profile' })).toBeVisible();

  await page.goto(await readEmailLink(account.email, 'verify'));
  await expect(page.getByText('Email verified.')).toBeVisible();
  await page.getByRole('link', { name: 'Continue' }).click();
  await logOut(page, account.username);

  await submitLogin(page, account.username, account.password);
  await expect(page.getByRole('button', { name: 'Create my own profile' })).toBeVisible();
});

test('the signup form checks the username characters', async ({ page }) => {
  await page.goto('/signup');
  const username = page.getByLabel('Username');
  await username.fill('not a name');
  const isRejected = await username.evaluate(
    (input: HTMLInputElement) => input.validity.patternMismatch,
  );
  expect(isRejected).toBe(true);
});

test('email login works and logout ends the session (AC-2)', async ({ page, playwright }) => {
  await page.goto('/login');
  await submitLogin(page, 'nurse@example.com', DEMO_PASSWORD);
  await expect(page.getByRole('heading', { name: 'Jobs' })).toBeVisible();
  const oldSession = await playwright.request.newContext({
    baseURL: APP_URL,
    storageState: await page.context().storageState(),
  });
  await expectSessionStatus(oldSession, 200);

  await logOut(page, 'nurse');
  await expectSessionStatus(oldSession, 401);
  await oldSession.dispose();
});

test('a reset link works once and ends older sessions (AC-3)', async ({
  page,
  playwright,
  expectedErrors,
}) => {
  expectedErrors.push(/status of 400 .*\/api\/auth\/reset-password$/);
  const account = makeAccount();
  const olderSession = await playwright.request.newContext({ baseURL: APP_URL });
  await postApi(olderSession, '/auth/signup', account);
  await page.goto('/forgot-password');
  await page.getByLabel('Email').fill(account.email);
  await page.getByRole('button', { name: 'Send reset link' }).click();
  const link = await readEmailLink(account.email, 'reset-password');

  await resetPassword(page, link, 'first-new-password');
  await expect(page.getByText('Password changed.')).toBeVisible();
  await expectSessionStatus(olderSession, 401);
  await resetPassword(page, link, 'second-new-password');
  await expect(page.getByRole('alert')).toHaveText('Invalid or expired link');

  await postApi(olderSession, '/auth/login', {
    identifier: account.username,
    password: 'first-new-password',
  });
  await olderSession.dispose();
});

async function resetPassword(page: Page, link: string, password: string) {
  await page.goto(link);
  await page.getByLabel('New password').fill(password);
  await page.getByRole('button', { name: 'Reset password' }).click();
}

async function expectSessionStatus(session: APIRequestContext, status: number) {
  const response = await session.get('/api/auth/me');
  expect(response.status()).toBe(status);
}
