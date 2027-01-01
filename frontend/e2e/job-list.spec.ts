import type { Page } from '@playwright/test';
import { logIn } from './support/accounts';
import { expectTotal, jobRows, openDetails, toggle } from './support/pages';
import { expect, test } from './support/test';

// The expected rows and totals follow from the demo nurse in seed_demo.py.
const SORTS = [
  { column: 'Total', first: 'Clinic Nurse 060', last: 'Registered Nurse 001' },
  { column: 'Title', first: 'Charge Nurse 002', last: 'Registered Nurse 056' },
  { column: 'Company', first: 'Harbor Care', last: 'Summit Medical' },
  { column: 'Location', first: 'Alphaton, TX', last: 'Remote, US' },
  { column: 'Salary', first: '$60,500', last: '$89,500' },
  { column: 'Date Posted', first: 'Clinic Nurse 045', last: 'Registered Nurse 001' },
  { column: 'Status', first: 'Charge Nurse 002', last: 'Clinic Nurse 005' },
];

const FILTERS: { name: string; total: number; apply: (page: Page) => Promise<unknown> }[] = [
  {
    name: 'text search',
    total: 12,
    apply: (page) => page.getByLabel('Search title or company').fill('Charge'),
  },
  {
    name: 'status',
    total: 1,
    apply: (page) => page.getByRole('search').getByLabel('Status').selectOption('applied'),
  },
  {
    name: 'minimum score',
    total: 10,
    apply: (page) => page.getByLabel('Minimum score').fill('90'),
  },
  {
    name: 'posted within 7 days',
    total: 14,
    apply: (page) => page.getByLabel('Posted').selectOption('7'),
  },
  {
    name: 'posted within 30 days',
    total: 45,
    apply: (page) => page.getByLabel('Posted').selectOption('30'),
  },
  { name: 'remote only', total: 15, apply: (page) => toggle(page.getByLabel('Remote only')) },
  { name: 'show closed', total: 63, apply: (page) => toggle(page.getByLabel('Show closed')) },
  { name: 'show hidden', total: 3, apply: (page) => toggle(page.getByLabel('Show hidden')) },
];

test.beforeEach(async ({ page }) => {
  await logIn(page.request, 'nurse');
});

test('the job list pages through 50 jobs at a time (AC-20)', async ({ page }) => {
  await page.goto('/jobs');
  await expectTotal(page, 60);
  await expect(jobRows(page)).toHaveCount(50);
  await expect(jobRows(page).first()).toContainText('Registered Nurse 001');

  await page.getByRole('button', { name: 'Next' }).click();
  await expect(jobRows(page)).toHaveCount(10);
  await expect(jobRows(page).first()).toContainText('Registered Nurse 051');

  await page.getByRole('button', { name: 'Previous' }).click();
  await expect(jobRows(page)).toHaveCount(50);
});

for (const { column, first, last } of SORTS) {
  test(`the job list sorts by ${column} both ways (AC-20)`, async ({ page }) => {
    // Score starts as the descending sort, so its first press turns it ascending.
    await page.goto('/jobs');
    const header = page.getByRole('columnheader', { name: column });
    await header.getByRole('button').first().click();
    await expect(header).toHaveAttribute('aria-sort', 'ascending');
    await expect(jobRows(page).first()).toContainText(first);

    await header.getByRole('button').first().click();
    await expect(header).toHaveAttribute('aria-sort', 'descending');
    await expect(jobRows(page).first()).toContainText(last);
  });
}

for (const { name, total, apply } of FILTERS) {
  test(`the ${name} filter narrows the job list (AC-20)`, async ({ page }) => {
    await page.goto('/jobs');
    await expectTotal(page, 60);
    await apply(page);
    await expectTotal(page, total);
  });
}

test('every job can be opened while the score breakdown is showing', async ({ page }) => {
  await page.goto('/jobs');
  await page.getByRole('button', { name: 'Score breakdown' }).click();
  await expect(page.getByRole('columnheader', { name: 'Align' })).toBeVisible();
  await openDetails(jobRows(page).first());
  await expect(page.getByRole('dialog')).toContainText('Role fit');
});
