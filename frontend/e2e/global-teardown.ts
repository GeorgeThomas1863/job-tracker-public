import { execSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { DROP_DATABASE_COMMAND } from './support/env';

// Playwright kills the API process outright, so its database is dropped from here.
export default function globalTeardown() {
  const frontend = fileURLToPath(new URL('..', import.meta.url));
  execSync(DROP_DATABASE_COMMAND, { cwd: frontend, stdio: 'inherit' });
}
