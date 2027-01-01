import type { Locator } from '@playwright/test';
import { logIn, signUp } from './support/accounts';
import { ORIGIN_HEADERS } from './support/env';
import { expectTotal, jobRow, jobRows } from './support/pages';
import { expect, test } from './support/test';

test('distance filters jobs, preserves statuses and survives reloads (AC-16 to AC-20)', async ({
  page,
  expectedErrors,
}) => {
  expectedErrors.push(/status of 422 .*\/api\/profile\/distance$/);
  await logIn(page.request, 'distance-nurse');
  const original = await (await page.request.get('/api/profile')).json();
  try {
    await page.goto('/jobs');
    const distance = page.getByRole('form', { name: 'Distance', exact: true });
    await distance.getByLabel('Zip code').fill('00011');
    await distance.getByLabel('Miles', { exact: true }).fill('25');
    await saveDistance(distance);
    await expectTotal(page, 32);
    await expect(jobRows(page)).toHaveCount(32);
    await expect(jobRow(page, 'Clinic Nurse 005')).toContainText(/Alphaton, TX.*0 mi/);
    await expect(jobRow(page, 'ICU Nurse 003')).toContainText('Deltaton, CO');
    await expect(jobRow(page, 'Nurse Practitioner 004')).toContainText('Charlieton, IL');
    await expect(jobRow(page, 'Charge Nurse 007')).toHaveCount(0);
    await expect(jobRow(page, 'ICU Nurse 008')).toHaveCount(0);
    await expect(jobRow(page, 'Registered Nurse 006')).toContainText('Remote, US');

    await page.reload();
    await expect(distance.getByLabel('Zip code')).toHaveValue('00011');
    await expect(distance.getByLabel('Miles', { exact: true })).toHaveValue('25');
    await page.goto('/profile');
    await expect(distance.getByLabel('Zip code')).toHaveValue('00011');
    await expect(distance.getByLabel('Miles', { exact: true })).toHaveValue('25');
    await expect(distance.getByLabel('Include remote jobs')).toBeChecked();
    await page.goto('/jobs');

    await distance.getByLabel('Include remote jobs').uncheck();
    await saveDistance(distance);
    await expectTotal(page, 18);
    await expect(jobRow(page, 'Registered Nurse 006')).toHaveCount(0);
    await expect(jobRow(page, 'Charge Nurse 002')).toContainText('Remote, US');
    await distance.getByLabel('Miles', { exact: true }).fill('500');
    await saveDistance(distance);
    await expectTotal(page, 18);
    await expect(jobRow(page, 'Charge Nurse 007')).toHaveCount(0);
    await expect(jobRow(page, 'ICU Nurse 008')).toHaveCount(0);

    const rows = await jobRows(page).allTextContents();
    await distance.getByLabel('Zip code').fill('99999');
    await distance.getByRole('button', { name: 'Save', exact: true }).click();
    await expect(distance.getByText('No US zip code 99999')).toBeVisible();
    await expect(jobRows(page)).toHaveText(rows);
    await distance.getByLabel('Zip code').fill('');
    await saveDistance(distance);
    await expectTotal(page, 60);
    await expect(jobRow(page, 'Charge Nurse 007')).toContainText('Deltaton, CO');
    await expect(jobRow(page, 'ICU Nurse 008')).toContainText('Charlieton, IL');
  } finally {
    const response = await page.request.put('/api/profile/distance', {
      headers: ORIGIN_HEADERS,
      data: {
        zip_code: original.zip_code,
        radius_miles: original.radius_miles,
        include_remote: original.include_remote,
      },
    });
    expect(response.ok()).toBe(true);
  }
});

test('Nursing needs a zip code before a new user can choose it (AC-21)', async ({
  page,
  expectedErrors,
}) => {
  expectedErrors.push(/status of 422 .*\/api\/profile\/preset$/);
  await signUp(page.request);
  await page.goto('/profile');
  await page.getByRole('button', { name: 'Use the Nursing preset' }).click();
  await expect(page.getByText('Enter your zip code first.')).toBeVisible();
  const distance = page.getByRole('form', { name: 'Distance', exact: true });
  await distance.getByLabel('Zip code').fill('00011');
  await saveDistance(distance);
  await page.getByRole('button', { name: 'Use the Nursing preset' }).click();
  await expect(page.getByRole('heading', { name: 'Jobs', exact: true })).toBeVisible();
});

async function saveDistance(form: Locator) {
  await form.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(form.getByRole('status')).toHaveText('Distance saved.');
}
