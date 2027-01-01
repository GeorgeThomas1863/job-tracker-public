import { fileURLToPath } from 'node:url';
import { signUp } from './support/accounts';
import { addWord, openProfile, saveProfile } from './support/pages';
import { expect, test } from './support/test';

const RESUME = fileURLToPath(new URL('./support/sample-resume.pdf', import.meta.url));
const DRAFT_SUMMARY = 'Sample summary from fake AI mode.';

test.beforeEach(async ({ page }) => {
  await signUp(page.request);
});

test('a target title alone confirms the profile and starts matching (AC-14)', async ({ page }) => {
  const popup = await openProfile(page);
  await addWord(popup, 'Target job titles *', 'Registered Nurse');
  await saveProfile(popup);
  const stats = page.getByRole('complementary', { name: 'Run Stats' });
  await expect(stats.getByText('Batch Filter')).toBeVisible();
  await expect(stats.getByText('Running')).toBeVisible();
});

test('a resume fills empty fields and keeps typed ones (AC-14)', async ({ page }) => {
  let popup = await openProfile(page);
  await addWord(popup, 'Target job titles *', 'Office Manager');
  await popup.getByText('More details (optional)').click();
  await popup.getByLabel('Years of experience').fill('12');

  await popup.getByLabel('Resume file').setInputFiles(RESUME);
  await expect(popup.getByText('Filled in:')).toBeVisible();
  const targets = popup.getByRole('list', { name: 'Target job titles * words' });
  await expect(targets).toContainText('Office Manager');
  await expect(targets).not.toContainText('Project Manager');
  await expect(popup.getByLabel('Years of experience')).toHaveValue('12');
  await expect(popup.getByRole('list', { name: 'Words in the title * words' })).toContainText(
    'project',
  );
  const summary = popup.getByLabel('Summary', { exact: true });
  await expect(summary).toHaveValue(DRAFT_SUMMARY);

  await summary.fill('I run busy offices.');
  await saveProfile(popup);
  popup = await openProfile(page);
  await expect(popup.getByLabel('Summary', { exact: true })).toHaveValue('I run busy offices.');
});

test('a bad number in a closed section opens it instead of blocking the save in silence', async ({
  page,
}) => {
  const popup = await openProfile(page);
  await addWord(popup, 'Target job titles *', 'Baker');
  const more = popup.getByText('More details (optional)');
  await more.click();
  const age = popup.getByLabel('Maximum posting age (days)');
  await age.fill('0');
  await more.click();
  await expect(age).toBeHidden();
  await popup.getByRole('button', { name: 'Save and Find Jobs' }).click();
  await expect(age).toBeVisible();
});
