import { fileURLToPath } from 'node:url';
import { signUpVerified } from './support/accounts';
import { addWord, createOwnProfile } from './support/pages';
import { expect, test } from './support/test';

const RESUME = fileURLToPath(new URL('./support/sample-resume.pdf', import.meta.url));
const DRAFT_SUMMARY = 'Sample summary from fake AI mode.';

test('a target title alone confirms the profile and starts matching (AC-14)', async ({ page }) => {
  await signUpVerified(page.request);
  await page.goto('/profile');
  await createOwnProfile(page);
  await addWord(page, 'Target titles', 'Registered Nurse');
  await page.getByRole('button', { name: 'Confirm profile' }).click();

  await page.getByRole('link', { name: 'View jobs' }).click();
  await expect(page.getByText('Scoring your jobs. Jobs waiting: 0.')).toBeVisible();
});

test('a resume fills empty fields and keeps typed ones (AC-14)', async ({ page }) => {
  await signUpVerified(page.request);
  await page.goto('/profile');
  await createOwnProfile(page);
  await addWord(page, 'Target titles', 'Office Manager');
  await page.getByLabel('Years of experience').fill('12');

  await page.getByText('Fill in from a resume (optional)').click();
  await page.getByLabel('Resume file').setInputFiles(RESUME);
  await page.getByRole('button', { name: 'Fill in empty fields' }).click();
  await expect(page.getByText('Filled in:')).toBeVisible();

  const targets = page.getByRole('list', { name: 'Target titles words' });
  await expect(targets).toContainText('Office Manager');
  await expect(targets).not.toContainText('Project Manager');
  await expect(page.getByLabel('Years of experience')).toHaveValue('12');
  await expect(page.getByRole('list', { name: 'Title keywords words' })).toContainText('project');
  const summary = page.getByLabel('Summary', { exact: true });
  await expect(summary).toHaveValue(DRAFT_SUMMARY);

  await summary.fill('I run busy offices.');
  await page.getByRole('button', { name: 'Confirm profile' }).click();
  await expect(page.getByText('Profile saved.')).toBeVisible();
  await page.reload();
  await expect(summary).toHaveValue('I run busy offices.');
});
