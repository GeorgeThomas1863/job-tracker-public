import { readFileSync } from 'node:fs';

export const API_PORT = 8010;
export const APP_PORT = 5183;
export const APP_URL = `http://localhost:${APP_PORT}`;
export const ORIGIN_HEADERS = { Origin: APP_URL };

const SERVE_SCRIPT = 'uv run --project ../backend python ../backend/scripts/serve_e2e.py';
export const SERVE_API_COMMAND = `${SERVE_SCRIPT} --port ${API_PORT} --app-url ${APP_URL}`;
export const DROP_DATABASE_COMMAND = `${SERVE_SCRIPT} --drop --port ${API_PORT}`;

// Written by serve_e2e.py, which also prints the emailed links there.
export const API_LOG = new URL(`../../../.claude/.tmp/e2e-api-${API_PORT}.log`, import.meta.url);

const SEED_SCRIPT = new URL('../../../backend/scripts/seed_demo.py', import.meta.url);
export const DEMO_PASSWORD = readDemoPassword();

function readDemoPassword(): string {
  const source = readFileSync(SEED_SCRIPT, 'utf8');
  const password = /^DEMO_PASSWORD = "([^"]+)"/m.exec(source)?.[1];
  if (!password) throw new Error(`No DEMO_PASSWORD line in ${SEED_SCRIPT.pathname}`);
  return password;
}
