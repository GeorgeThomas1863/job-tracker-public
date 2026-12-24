import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { expect, type APIRequestContext } from '@playwright/test';
import { API_LOG, DEMO_PASSWORD, ORIGIN_HEADERS } from './env';

export interface Account {
  email: string;
  username: string;
  password: string;
}

export function makeAccount(): Account {
  const username = `e2e-${randomUUID().slice(0, 12)}`;
  return { email: `${username}@example.com`, username, password: DEMO_PASSWORD };
}

export async function postApi(request: APIRequestContext, path: string, data: object) {
  const response = await request.post(`/api${path}`, { data, headers: ORIGIN_HEADERS });
  expect(response.ok(), `POST ${path} returned ${response.status()}`).toBe(true);
}

export async function logIn(request: APIRequestContext, username: string) {
  await postApi(request, '/auth/login', { identifier: username, password: DEMO_PASSWORD });
}

export async function signUpVerified(request: APIRequestContext) {
  const account = makeAccount();
  await postApi(request, '/auth/signup', account);
  const link = await readEmailLink(account.email, 'verify');
  await postApi(request, '/auth/verify', { token: new URL(link).searchParams.get('token') });
}

export async function readEmailLink(email: string, page: 'verify' | 'reset-password') {
  const printed = new RegExp(
    `To: ${email}\\r?\\nSubject: [^\\n]+\\n\\r?\\n(\\S+/${page}\\?token=\\S+)`,
  );
  let link = '';
  await expect
    .poll(async () => {
      link = printed.exec(await readFile(API_LOG, 'utf8'))?.[1] ?? '';
      return link;
    })
    .not.toBe('');
  return link;
}
