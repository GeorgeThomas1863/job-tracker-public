import { formatLocalDate } from '../src/pages/jobs/localDate';
import { logIn } from './support/accounts';
import { closePanel, jobRow, openDetails, toggle } from './support/pages';
import { expect, test } from './support/test';

// Each test changes its own demo job, so they can run side by side.
test.beforeEach(async ({ page }) => {
  await logIn(page.request, 'accountant');
  await page.goto('/jobs');
});

test('status, notes and applied date survive a reload (AC-21)', async ({ page }) => {
  const today = formatLocalDate(new Date());
  await openDetails(jobRow(page, 'Senior Accountant 006'));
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
  await openDetails(row);
  await page.getByRole('button', { name: 'Hide job' }).click();
  await expect(page.getByRole('button', { name: 'Restore job' })).toBeVisible();
  await closePanel(page);
  await expect(row).toHaveCount(0);

  await toggle(page.getByLabel('Show hidden'));
  await openDetails(row);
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
  await openDetails(jobRow(page, 'Senior Accountant 006'));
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

test('a note typed in the table survives a reload', async ({ page }) => {
  const row = jobRow(page, 'Payroll Accountant 008');
  await row.getByRole('button', { name: /^Notes for/ }).click();
  await row.getByRole('textbox').fill('Ask about hours.');
  const saved = page.waitForResponse((reply) => reply.request().method() === 'PATCH');
  await row.getByRole('textbox').blur();
  await saved;
  await page.reload();
  await expect(row).toContainText('Ask about hours.');
});

test('a note still being typed is saved when the browser goes back', async ({ page }) => {
  await page.goto('/account');
  await page.getByRole('link', { name: 'Jobs', exact: true }).click();
  const row = jobRow(page, 'Payroll Accountant 016');
  await row.getByRole('button', { name: /^Notes for/ }).click();
  await row.getByRole('textbox').fill('Ask about parking.');
  await page.goBack();
  await expect(page).toHaveURL(/\/account$/);
  await page.goto('/jobs');
  await expect(row).toContainText('Ask about parking.');
});

test('the Back button closes Run Stats and stays on the jobs page', async ({ page }) => {
  await page.goto('/account');
  await page.getByRole('link', { name: 'Jobs', exact: true }).click();
  await page.getByRole('button', { name: 'View Run Stats' }).click();
  const stats = page.getByRole('complementary', { name: 'Run Stats' });
  await expect(stats).toBeVisible();
  await page.goBack();
  await expect(stats).toBeHidden();
  await expect(page).toHaveURL(/\/jobs$/);
});
