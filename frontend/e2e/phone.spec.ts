import type { Page } from '@playwright/test';
import { logIn, signUp } from './support/accounts';
import { createOwnProfile, jobRows } from './support/pages';
import { mockRuns } from './support/runs';
import { expect, test } from './support/test';

test.use({ viewport: { width: 390, height: 844 } });

test('signup fits a phone screen', async ({ page }) => {
  await page.goto('/signup');
  await expect(page.getByRole('button', { name: 'Sign up' })).toBeVisible();
  await expectNothingOverflows(page);
});

test('the preset choice, profile form and resume fill fit a phone screen', async ({ page }) => {
  await signUp(page.request);
  await page.goto('/profile');
  await expect(page.getByRole('button', { name: 'Use the CTI preset' })).toBeVisible();
  await expectNothingOverflows(page);
  await createOwnProfile(page);
  await page.getByText('Fill in from a resume (optional)').click();
  await expect(page.getByRole('button', { name: 'Confirm profile' })).toBeVisible();
  await expectNothingOverflows(page);
});

for (const path of ['/jobs', '/applications']) {
  test(`${path} and its filters fit a phone screen`, async ({ page }) => {
    await logIn(page.request, 'nurse');
    await page.goto(path);
    await expect(jobRows(page).first()).toBeVisible();
    await expectNothingOverflows(page);

    await page.getByRole('button', { name: 'Filters' }).click();
    await expect(page.getByLabel('Search title or company')).toBeVisible();
    await expectNothingOverflows(page);
  });
}

test('distance can be saved on a phone without sideways scrolling (AC-22)', async ({ page }) => {
  await signUp(page.request);
  await page.goto('/profile');
  const distance = page.getByRole('form', { name: 'Distance', exact: true });
  await distance.getByLabel('Zip code').fill('00011');
  await distance.getByLabel('Miles', { exact: true }).fill('25');
  await distance.getByLabel('Include remote jobs').uncheck();
  await distance.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(distance.getByRole('status')).toHaveText('Distance saved.');
  await expectNothingOverflows(page);
  await page.getByRole('button', { name: 'Use the Nursing preset' }).click();
  await expect(page.getByRole('heading', { name: 'Jobs', exact: true })).toBeVisible();
  await expect(distance.getByLabel('Zip code')).toHaveValue('00011');
  await expectNothingOverflows(page);
  await distance.getByLabel('Miles', { exact: true }).fill('500');
  await distance.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(distance.getByRole('status')).toHaveText('Distance saved.');
  await expectNothingOverflows(page);
});

test('the companies page fits a phone screen', async ({ page }) => {
  await logIn(page.request, 'admin');
  await page.goto('/admin/companies');
  await expect(jobRows(page).first()).toBeVisible();
  await expectNothingOverflows(page);

  await page.getByRole('button', { name: /^CTI/ }).click();
  await page.getByRole('button', { name: 'Not on CTI' }).click();
  await expect(page.getByRole('button', { name: /^Add all/ })).toBeVisible();
  await expectNothingOverflows(page);
});

test('the runs pages fit a phone screen', async ({ page }) => {
  await logIn(page.request, 'admin');
  await mockRuns(page);
  await page.goto('/admin/runs');
  await expect(jobRows(page).first()).toBeVisible();
  await expectNothingOverflows(page);

  await page.getByRole('link', { name: 'Run 1' }).click();
  await expect(jobRows(page).first()).toBeVisible();
  await expectNothingOverflows(page);
});

// Checks every element, because a clipped or scrolling box can hide overflow from the page width.
async function expectNothingOverflows(page: Page) {
  const overflowing = await page.evaluate(() => {
    const width = document.documentElement.clientWidth;
    const found: string[] = [];
    for (const element of document.querySelectorAll<HTMLElement>('body *')) {
      const box = element.getBoundingClientRect();
      // Boxes of one pixel or less are text kept for screen readers.
      if (box.width <= 1 || element.closest('svg')) continue;
      const isOutside = box.right > width + 1 || box.left < -1;
      const isCutOff =
        !element.matches('input, select, textarea') &&
        element.clientWidth > 1 &&
        element.scrollWidth > element.clientWidth + 1;
      if (isOutside || isCutOff)
        found.push(`${element.tagName} ${element.className} ${element.textContent.slice(0, 40)}`);
    }
    return found;
  });
  expect(overflowing).toEqual([]);
}
