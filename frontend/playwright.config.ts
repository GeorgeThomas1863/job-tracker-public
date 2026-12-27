import { defineConfig } from '@playwright/test';
import {
  API_PORT,
  APP_PORT,
  APP_URL,
  SERVE_API_COMMAND,
  SITE_ACCESS_FILE,
} from './e2e/support/env';

const API_URL = `http://127.0.0.1:${API_PORT}`;

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  workers: 4,
  expect: { timeout: 10_000 },
  reporter: 'list',
  globalSetup: './e2e/global-setup.ts',
  globalTeardown: './e2e/global-teardown.ts',
  use: { baseURL: APP_URL, storageState: SITE_ACCESS_FILE },
  webServer: [
    { command: SERVE_API_COMMAND, url: `${API_URL}/api/health`, timeout: 90_000 },
    {
      command: 'npm run dev',
      url: APP_URL,
      env: {
        API_PROXY_TARGET: API_URL,
        APP_ENV_FILE: '',
        FRONTEND_PORT: String(APP_PORT),
        BACKEND_PORT: String(API_PORT),
        VITE_CACHE_DIR: 'node_modules/.vite-e2e',
      },
    },
  ],
});
