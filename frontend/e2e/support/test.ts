import { test as base, expect, type ConsoleMessage } from '@playwright/test';

// Each pattern is matched against an error's text followed by the address that raised it.
// A logged-out visit asks who is logged in, and the browser logs the 401 reply itself.
const LOGGED_OUT_CHECK = /status of 401 .*\/api\/auth\/me$/;

export const test = base.extend<{ expectedErrors: RegExp[] }>({
  expectedErrors: [
    async ({ context }, use) => {
      const expected = [LOGGED_OUT_CHECK];
      const errors: ConsoleMessage[] = [];
      const crashes: string[] = [];
      context.on('console', (message) => {
        if (message.type() === 'error') errors.push(message);
      });
      context.on('weberror', (webError) => crashes.push(webError.error().message));
      await use(expected);
      const unexpected = [...crashes];
      for (const message of errors) {
        const error = `${message.text()} ${message.location().url}`;
        if (!isExpected(error, expected)) unexpected.push(error);
      }
      expect(unexpected, 'unexpected browser console errors').toEqual([]);
    },
    { auto: true },
  ],
});

function isExpected(error: string, expected: RegExp[]): boolean {
  for (const pattern of expected) {
    if (pattern.test(error)) return true;
  }
  return false;
}

export { expect };
