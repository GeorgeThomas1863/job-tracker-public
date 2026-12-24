import { defineConfig } from '@playwright/test';
import { API_PORT, APP_PORT, APP_URL, SERVE_API_COMMAND } from './e2e/support/env';

const API_URL = `http://127.0.0.1:${API_PORT}`;

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  workers: 4,
  expect: { timeout: 10_000 },
  reporter: 'list',
  globalTeardown: './e2e/global-teardown.ts',
  use: { baseURL: APP_URL },
  webServer: [
    { command: SERVE_API_COMMAND, url: `${API_URL}/api/health`, timeout: 90_000 },
    {
      command: `npm run dev -- --port ${APP_PORT}`,
      url: APP_URL,
      env: { API_PROXY_TARGET: API_URL },
    },
  ],
});
