import { vi } from 'vitest';

export interface FakeReply {
  path: string;
  method?: string;
  status?: number;
  body?: unknown;
  // Holds the reply back until this settles.
  after?: Promise<unknown>;
}

export function fakeApi(replies: FakeReply[]) {
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), 'http://localhost');
    const path = url.pathname + url.search;
    const method = init?.method ?? 'GET';
    for (const reply of replies) {
      if (reply.path !== path || (reply.method ?? 'GET') !== method) continue;
      await reply.after;
      if (reply.status === 204) return new Response(null, { status: 204 });
      return Response.json(reply.body ?? {}, { status: reply.status ?? 200 });
    }
    throw new Error(`Unexpected test request: ${method} ${path}`);
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

export function holdReply() {
  let release = () => {};
  const after = new Promise<void>((resolve) => {
    release = resolve;
  });
  return { after, release };
}

export function countCalls(fetch: ReturnType<typeof fakeApi>, path: string): number {
  let count = 0;
  for (const [url] of fetch.mock.calls) {
    if (url === path) count += 1;
  }
  return count;
}

export function readSentBody(fetch: ReturnType<typeof fakeApi>, method: string): unknown {
  for (const [, init] of fetch.mock.calls) {
    if (init?.method === method) return JSON.parse(String(init.body));
  }
  throw new Error(`No ${method} request was sent`);
}
