import { SITE_PASSWORD } from './support/env';
import { expect, test } from './support/test';

test.use({ storageState: { cookies: [], origins: [] } });

test('the site password comes before the account login', async ({ page, expectedErrors }) => {
  expectedErrors.push(/status of 401 .*\/api\/site-access$/);
  await page.goto('/login');
  const password = page.getByLabel('Welcome to the Job Scraper 3000');
  await expect(password).toHaveValue('');
  await password.fill('wrong');
  await page.getByRole('button', { name: 'Submit' }).click();
  await page.getByRole('button', { name: 'LOGIN FAIL' }).click();

  await password.fill(SITE_PASSWORD);
  await password.press('Enter');
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeVisible();
});
