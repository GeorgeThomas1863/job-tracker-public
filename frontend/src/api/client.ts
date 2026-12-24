import type { CompanyQuery, JobQuery, RunQuery } from './types';

type QueryValue = string | number | boolean | null | undefined;
type ApiQuery = Record<string, QueryValue> | JobQuery | CompanyQuery | RunQuery;
interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  query?: ApiQuery;
  body?: unknown;
  signal?: AbortSignal;
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const url = buildUrl(path, options.query);
  const init = buildRequest(options);
  const response = await sendRequest(url, init);
  if (!response.ok) throw await readApiError(response);
  if (response.status === 204) return undefined as T;
  try {
    return (await response.json()) as T;
  } catch (cause) {
    throw new Error(`Invalid JSON response from ${init.method} ${url}`, { cause });
  }
}

function buildUrl(path: string, query?: object): string {
  if (!path.startsWith('/') || path.startsWith('//') || path.includes('://'))
    throw new Error('API paths must start with a single slash');
  const url = new URL(`/api${path}`, window.location.origin);
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null) url.searchParams.set(key, String(value));
  }
  return url.pathname + url.search;
}

function buildRequest({ method = 'GET', body, signal }: RequestOptions): RequestInit {
  const headers = new Headers({ Accept: 'application/json' });
  const init: RequestInit = { method, credentials: 'include', headers, signal };
  if (body === undefined) return init;
  if (body instanceof FormData) {
    init.body = body;
    return init;
  }
  headers.set('Content-Type', 'application/json');
  init.body = JSON.stringify(body);
  return init;
}

async function sendRequest(url: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init);
  } catch (cause) {
    if (cause instanceof Error && cause.name === 'AbortError') throw cause;
    throw new Error(`Request failed: ${init.method} ${url}`, { cause });
  }
}

async function readApiError(response: Response): Promise<ApiError> {
  const text = await response.text();
  const fallback = response.statusText || 'Request failed';
  let body: unknown;
  try {
    body = JSON.parse(text);
  } catch {
    return new ApiError(response.status, fallback);
  }
  if (
    typeof body === 'object' &&
    body !== null &&
    'detail' in body &&
    typeof body.detail === 'string'
  ) {
    return new ApiError(response.status, body.detail);
  }
  return new ApiError(response.status, fallback);
}

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}
