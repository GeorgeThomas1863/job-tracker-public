import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const API_PORT = 8010;
export const APP_PORT = 5183;
export const APP_URL = `http://localhost:${APP_PORT}`;
export const ORIGIN_HEADERS = { Origin: APP_URL };

const SERVE_SCRIPT = 'uv run --project ../backend python ../backend/scripts/serve_e2e.py';
export const SERVE_API_COMMAND = `${SERVE_SCRIPT} --port ${API_PORT} --app-url ${APP_URL}`;
export const DROP_DATABASE_COMMAND = `${SERVE_SCRIPT} --drop --port ${API_PORT}`;

// Written by serve_e2e.py, which also prints the emailed links there.
export const API_LOG = new URL(`../../../.claude/.tmp/e2e-api-${API_PORT}.log`, import.meta.url);

// Written by global-setup.ts: the cookie that opens the site.
export const SITE_ACCESS_FILE = fileURLToPath(
  new URL('../../../.claude/.tmp/e2e-site-access.json', import.meta.url),
);

export const DEMO_PASSWORD = readScriptText('seed_demo.py', 'DEMO_PASSWORD');
export const SITE_PASSWORD = readScriptText('serve_e2e.py', 'SITE_PASSWORD');

function readScriptText(script: string, name: string): string {
  const file = new URL(`../../../backend/scripts/${script}`, import.meta.url);
  const text = new RegExp(`^${name} = "([^"]+)"`, 'm').exec(readFileSync(file, 'utf8'))?.[1];
  if (!text) throw new Error(`No ${name} line in ${file.pathname}`);
  return text;
}
