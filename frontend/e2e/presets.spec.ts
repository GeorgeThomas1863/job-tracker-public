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

test('a change to preset answers is saved for that user only', async ({ page, browser }) => {
  const word = `skill-${Date.now()}`;
  await signUp(page.request);
  let popup = await openProfile(page);
  await popup.getByRole('radio', { name: /CTI/ }).check();
  await popup.getByText('More details (optional)').click();
  await addWord(popup, 'Skills', word);
  await saveProfile(popup);
  popup = await openProfile(page);
  await expect(popup.getByRole('radio', { name: /My settings/ })).toBeChecked();
  await expect(popup.getByText(/Started from the CTI preset/)).toBeVisible();
  await popup.getByText('More details (optional)').click();
  await expect(popup.getByRole('list', { name: 'Skills words' })).toContainText(word);

  const context = await browser.newContext({ baseURL: APP_URL, storageState: SITE_ACCESS_FILE });
  const other = await context.newPage();
  await joinCti(other);
  const otherPopup = await openProfile(other);
  await expect(otherPopup.getByRole('radio', { name: /CTI/ })).toBeChecked();
  // The preset's own title shows that the answers have loaded, so the word cannot arrive later.
  await expect(otherPopup.getByRole('list', { name: /^Target job titles.* words$/ })).toContainText(
    'Cyber Threat Intelligence',
  );
  await expect(otherPopup.getByText(word)).toHaveCount(0);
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
  await expect(popup.getByRole('radio', { name: /CTI/ })).toBeChecked();
  await expect(popup.getByText(/These are the CTI preset.s answers/)).toBeVisible();
  await expect(popup.getByText('Baker')).toHaveCount(0);
});

async function joinCti(page: Page) {
  await signUp(page.request);
  const popup = await openProfile(page);
  await popup.getByRole('radio', { name: /CTI/ }).check();
  await saveProfile(popup);
}
