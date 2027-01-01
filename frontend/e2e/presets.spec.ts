import type { Page } from '@playwright/test';
import { signUp } from './support/accounts';
import { APP_URL, SITE_ACCESS_FILE } from './support/env';
import { addWord, openProfile, saveProfile } from './support/pages';
import { expect, test } from './support/test';

test('a new user picks CTI, answers nothing and reaches the job list', async ({ page }) => {
  await joinCti(page);
  await expect(page).toHaveURL(/\/jobs/);
  await expect(page.getByText('Scoring your first jobs')).toBeVisible();
});

test('one user edits a preset and another user sees the change', async ({ page, browser }) => {
  const word = `skill-${Date.now()}`;
  await joinCti(page);
  const popup = await openProfile(page);
  await expect(popup.getByText(/changes it for everyone/)).toBeVisible();
  await popup.getByText('More details (optional)').click();
  await addWord(popup, 'Skills', word);
  await saveProfile(popup);

  const context = await browser.newContext({ baseURL: APP_URL, storageState: SITE_ACCESS_FILE });
  const other = await context.newPage();
  await joinCti(other);
  const otherPopup = await openProfile(other);
  await otherPopup.getByText('More details (optional)').click();
  await expect(otherPopup.getByRole('list', { name: 'Skills words' })).toContainText(word);
  await context.close();
});

test('an own profile can be swapped for a preset', async ({ page }) => {
  await signUp(page.request);
  let popup = await openProfile(page);
  await addWord(popup, 'Target job titles *', 'Baker');
  await saveProfile(popup);

  popup = await openProfile(page);
  await popup.getByRole('radio', { name: /CTI/ }).check();
  page.once('dialog', (dialog) => void dialog.accept());
  await saveProfile(popup);
  popup = await openProfile(page);
  await expect(popup.getByText(/changes it for everyone/)).toBeVisible();
  await expect(popup.getByText('Baker')).toHaveCount(0);
});

async function joinCti(page: Page) {
  await signUp(page.request);
  const popup = await openProfile(page);
  await popup.getByRole('radio', { name: /CTI/ }).check();
  await saveProfile(popup);
}
