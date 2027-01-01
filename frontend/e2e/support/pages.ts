import type { Locator, Page } from '@playwright/test';
import { expect } from './test';

export async function logOut(page: Page, username: string) {
  await page.getByText(username, { exact: true }).click();
  await page.getByRole('button', { name: 'Log out' }).click();
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeVisible();
}

export async function submitLogin(page: Page, identifier: string, password: string) {
  await page.getByLabel('Email or username').fill(identifier);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Log in' }).click();
}

export function profilePopup(page: Page): Locator {
  return page.getByRole('dialog', { name: /job profile/ });
}

// A new user's popup also opens by itself after signup. This opens it for a session made without the form.
export async function openProfile(page: Page): Promise<Locator> {
  await page.goto('/account');
  await page.getByRole('button', { name: 'Edit Job Profile' }).click();
  const popup = profilePopup(page);
  await expect(popup.getByLabel('Target job titles *', { exact: true })).toBeVisible();
  return popup;
}

export async function saveProfile(popup: Locator) {
  await popup.getByRole('button', { name: /^Save/ }).click();
  await expect(popup).toBeHidden();
}

export async function openDetails(row: Locator) {
  await row.getByRole('button', { name: /^Details for/ }).click();
}

export async function addWord(page: Page | Locator, field: string, word: string) {
  const input = page.getByLabel(field, { exact: true });
  await input.fill(word);
  await input.press('Enter');
}

export function jobRows(page: Page): Locator {
  return page.locator('tbody tr');
}

export function jobRow(page: Page, title: string): Locator {
  return jobRows(page).filter({ hasText: title });
}

export async function expectTotal(page: Page, total: number) {
  await expect(page.getByRole('navigation', { name: 'Pagination' })).toContainText(
    `· ${total} results`,
  );
}

// A filter lives in the address, so its box ticks a moment after the press.
export async function toggle(box: Locator, isTicked = true) {
  await box.click();
  await expect(box).toBeChecked({ checked: isTicked });
}

export async function closePanel(page: Page) {
  await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click();
  await expect(page.getByRole('dialog')).toBeHidden();
}
