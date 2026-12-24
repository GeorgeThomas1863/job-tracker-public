import { formatLocalDate } from '../src/pages/jobs/localDate';
import { logIn } from './support/accounts';
import { closePanel, jobRow, toggle } from './support/pages';
import { expect, test } from './support/test';

// Each test changes its own demo job, so they can run side by side.
test.beforeEach(async ({ page }) => {
  await logIn(page.request, 'accountant');
  await page.goto('/jobs');
});

test('status, notes and applied date survive a reload (AC-21)', async ({ page }) => {
  const today = formatLocalDate(new Date());
  await jobRow(page, 'Senior Accountant 006').getByRole('button').click();
  const panel = page.getByRole('dialog');
  await panel.getByLabel('Status').selectOption('applied');
  await expect(panel.getByLabel('Applied date')).toHaveValue(today);
  await panel.getByLabel('Notes').fill('Sent the application.');
  await panel.getByLabel('Notes').blur();
  await expect(panel.getByText('Saved', { exact: true })).toBeVisible();

  await page.reload();
  await expect(panel.getByLabel('Status')).toHaveValue('applied');
  await expect(panel.getByLabel('Applied date')).toHaveValue(today);
  await expect(panel.getByLabel('Notes')).toHaveValue('Sent the application.');
});

test('a hidden job comes back with its earlier status (AC-22)', async ({ page }) => {
  const row = jobRow(page, 'Tax Accountant 007');
  await row.getByRole('button').click();
  await page.getByRole('button', { name: 'Hide job' }).click();
  await expect(page.getByRole('button', { name: 'Restore job' })).toBeVisible();
  await closePanel(page);
  await expect(row).toHaveCount(0);

  await toggle(page.getByLabel('Show hidden'));
  await row.getByRole('button').click();
  await page.getByRole('button', { name: 'Restore job' }).click();
  await expect(page.getByRole('button', { name: 'Hide job' })).toBeVisible();
  await closePanel(page);
  await expect(row).toHaveCount(0);

  await toggle(page.getByLabel('Show hidden'), false);
  await expect(row.getByRole('combobox')).toHaveValue('phone_screen');
});

test('the Back button keeps notes on screen when they cannot be saved', async ({
  page,
  expectedErrors,
}) => {
  expectedErrors.push(/status of 500 .*\/api\/jobs\/\d+$/);
  await page.route(/\/api\/jobs\/\d+$/, (route) =>
    route.request().method() === 'PATCH'
      ? route.fulfill({ status: 500, json: { detail: 'Server is down' } })
      : route.continue(),
  );
  await jobRow(page, 'Senior Accountant 006').getByRole('button').click();
  const panel = page.getByRole('dialog');
  await panel.getByLabel('Notes').fill('Call Friday.');

  await page.goBack();
  await expect(panel.getByText('Notes not saved: Server is down.')).toBeVisible();
  await expect(panel.getByLabel('Notes')).toHaveValue('Call Friday.');
  await expect(page).toHaveURL(/job=/);

  await page.goBack();
  await expect(panel).toBeHidden();
  await expect(page).toHaveURL(/\/jobs$/);
});
