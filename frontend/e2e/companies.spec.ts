import { logIn } from './support/accounts';
import { expect, test } from './support/test';

// Ends with CTI's list empty again, because other tests share the preset.
test('an admin adds companies to a preset and takes them off again', async ({ page }) => {
  page.on('dialog', (dialog) => void dialog.accept());
  await logIn(page.request, 'admin');
  await page.goto('/admin/companies');
  await page.getByRole('button', { name: 'CTI no list' }).click();
  await page.getByRole('button', { name: 'Not on CTI' }).click();
  await page.getByLabel('Search companies').fill('Cedar Accounting');
  await page.getByRole('button', { name: 'Add all 1', exact: true }).click();
  await expect(page.getByRole('button', { name: 'CTI 1', exact: true })).toBeVisible();

  await page.getByRole('button', { name: 'On CTI', exact: true }).click();
  await page.getByRole('button', { name: 'Remove Cedar Accounting' }).click();
  await expect(page.getByRole('button', { name: 'CTI no list' })).toBeVisible();
});
