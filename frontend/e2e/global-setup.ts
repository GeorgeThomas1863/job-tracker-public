import { request } from '@playwright/test';
import { APP_URL, ORIGIN_HEADERS, SITE_ACCESS_FILE, SITE_PASSWORD } from './support/env';

// Every test starts past the site password. site-password.spec.ts tests the page itself.
export default async function globalSetup() {
  const visitor = await request.newContext({ baseURL: APP_URL });
  const response = await visitor.post('/api/site-access', {
    data: { password: SITE_PASSWORD },
    headers: ORIGIN_HEADERS,
  });
  if (!response.ok()) throw new Error(`The site password was refused: ${response.status()}`);
  await visitor.storageState({ path: SITE_ACCESS_FILE });
  await visitor.dispose();
}
