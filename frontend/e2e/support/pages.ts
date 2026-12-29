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

export async function createOwnProfile(page: Page) {
  await page.getByRole('button', { name: 'Create my own profile' }).click();
}

export async function addWord(page: Page, field: string, word: string) {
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
