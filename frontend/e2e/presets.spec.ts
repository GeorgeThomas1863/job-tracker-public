import { signUpVerified } from './support/accounts';
import { APP_URL, SITE_ACCESS_FILE } from './support/env';
import { addWord, createOwnProfile } from './support/pages';
import { expect, test } from './support/test';

test('a new user picks CTI, answers nothing and reaches the job list', async ({ page }) => {
  await signUpVerified(page.request);
  await page.goto('/profile');
  await page.getByRole('button', { name: 'Use the CTI preset' }).click();
  await expect(page.getByRole('heading', { name: 'Jobs', exact: true })).toBeVisible();
  await expect(page.getByText('Scoring your jobs. Jobs waiting: 0.')).toBeVisible();
});

test('one user edits a preset and another user sees the change', async ({ page, browser }) => {
  const word = `skill-${Date.now()}`;
  await signUpVerified(page.request);
  await page.goto('/profile');
  await page.getByRole('button', { name: 'Use the CTI preset' }).click();
  await expect(page.getByRole('heading', { name: 'Jobs', exact: true })).toBeVisible();
  await page.goto('/profile');
  await addWord(page, 'Skills', word);
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByText('Profile saved.')).toBeVisible();

  const context = await browser.newContext({ baseURL: APP_URL, storageState: SITE_ACCESS_FILE });
  const other = await context.newPage();
  await signUpVerified(other.request);
  await other.goto('/profile');
  await other.getByRole('button', { name: 'Use the CTI preset' }).click();
  await expect(other.getByRole('heading', { name: 'Jobs', exact: true })).toBeVisible();
  await other.goto('/profile');
  await expect(other.getByRole('list', { name: 'Skills words' })).toContainText(word);
  await context.close();
});

test('an own profile can be swapped for a preset', async ({ page }) => {
  await signUpVerified(page.request);
  await page.goto('/profile');
  await createOwnProfile(page);
  await addWord(page, 'Target titles', 'Baker');
  await page.getByRole('button', { name: 'Confirm profile' }).click();
  await expect(page.getByText('Profile saved.')).toBeVisible();

  page.once('dialog', (dialog) => void dialog.accept());
  await page.getByLabel('Profile in use').selectOption('CTI');
  await page.getByRole('button', { name: 'Switch' }).click();
  await expect(page.getByText(/changes it for everyone/)).toBeVisible();
  await expect(page.getByRole('list', { name: 'Target titles words' })).not.toContainText('Baker');
});
