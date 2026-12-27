import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { parseEnv } from 'node:util';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

// The backend reads the same file, see backend/app/config.py.
const SETTINGS_FILE =
  process.env.APP_ENV_FILE ?? fileURLToPath(new URL('../.env', import.meta.url));
const SETTINGS = {
  ...(existsSync(SETTINGS_FILE) ? parseEnv(readFileSync(SETTINGS_FILE, 'utf8')) : {}),
  ...process.env,
};
const FRONTEND_PORT = readPort('FRONTEND_PORT');
const BACKEND_PORT = readPort('BACKEND_PORT');
const API_PROXY_TARGET = process.env.API_PROXY_TARGET ?? `http://localhost:${BACKEND_PORT}`;

export default defineConfig({
  plugins: [react()],
  envDir: false,
  // Vite keeps its one-server lock here, so the browser tests set their own folder.
  cacheDir: process.env.VITE_CACHE_DIR,
  server: {
    port: FRONTEND_PORT,
    strictPort: true,
    // xfwd passes on each visitor's address, which the backend's password limits count by.
    proxy: { '/api': { target: API_PROXY_TARGET, xfwd: true } },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    restoreMocks: true,
    unstubGlobals: true,
  },
});

function readPort(name: string): number {
  const value = SETTINGS[name];
  const port = Number(value);
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error(
      `Set ${name} in .env to a port number from 1 to 65535 (found: ${value || 'nothing'})`,
    );
  }
  return port;
}
